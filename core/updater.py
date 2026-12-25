"""Safe GitHub Releases updater for the per-user Windows installation."""

import hashlib
import json
import logging
import os
import shutil
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Optional

import config

LATEST_RELEASE_URL = "https://api.github.com/repos/Nickolas-Costa/ATLAS/releases/latest"
CHECK_INTERVAL_SECONDS = 24 * 60 * 60
CHECK_DELAY_SECONDS = 15
MAX_RELEASE_METADATA_BYTES = 2 * 1024 * 1024
MAX_INSTALLER_BYTES = 500 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
TRANSACTION_ID = re.compile(r"[0-9a-f]{32}")
VERSION_PATTERN = re.compile(r"^v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
SHA256_PATTERN = re.compile(r"^sha256:([a-fA-F0-9]{64})$")
ALLOWED_REDIRECT_HOSTS = {
    "api.github.com",
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
}


class UpdateError(RuntimeError):
    """Raised when an update cannot be trusted or staged."""


class UpdateCancelled(UpdateError):
    """Raised when an automatic download is disabled before it is staged."""


def parse_stable_version(value: str) -> Optional[tuple[int, int, int]]:
    match = VERSION_PATTERN.fullmatch(str(value or "").strip())
    return tuple(int(part) for part in match.groups()) if match else None


def _safe_urlopen(request, timeout=10):
    opener = urllib.request.build_opener(_GitHubRedirectHandler())
    return opener.open(request, timeout=timeout)


class _GitHubRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        parsed = urllib.parse.urlparse(new_url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in ALLOWED_REDIRECT_HOSTS
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in (None, 443)
        ):
            raise urllib.error.HTTPError(
                new_url, code, "Redirect host is not allowed", headers, response
            )
        return super().redirect_request(request, response, code, message, headers, new_url)


def verify_authenticode(path: Path) -> str:
    """Reject invalid signatures; GitHub's published digest also permits unsigned assets."""
    if os.name != "nt":
        raise UpdateError("A validação do instalador só está disponível no Windows.")

    script = (
        "$sig = Get-AuthenticodeSignature -LiteralPath $env:ATLAS_UPDATE_FILE; "
        "Write-Output ($sig.Status.ToString())"
    )
    env = os.environ.copy()
    env["ATLAS_UPDATE_FILE"] = str(path)
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UpdateError(f"Não foi possível validar a assinatura do instalador: {exc}") from exc

    if result.returncode != 0:
        message = result.stderr.strip() or "Falha na verificação Authenticode."
        raise UpdateError(message)

    status = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
    if status not in {"Valid", "NotSigned"}:
        raise UpdateError(f"A assinatura Authenticode do instalador não é confiável ({status or 'desconhecida'}).")
    return status


def _is_allowed_release_asset_url(url: str, tag: str, filename: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
    ):
        return False
    expected_path = (
        "/Nickolas-Costa/ATLAS/releases/download/"
        + urllib.parse.quote(tag, safe="")
        + "/"
        + urllib.parse.quote(filename, safe="")
    )
    return parsed.path == expected_path


class UpdateManager:
    def __init__(
        self,
        *,
        current_version: str,
        install_dir: Path,
        data_dir: Path,
        helper_path: Path,
        opener: Callable = _safe_urlopen,
        signature_verifier: Callable[[Path], str] = verify_authenticode,
        process_launcher: Callable = subprocess.Popen,
        clock: Callable[[], float] = time.time,
        supported: bool = True,
    ):
        self.current_version = current_version
        self.install_dir = Path(install_dir).resolve()
        self.data_dir = Path(data_dir).resolve()
        self.helper_path = Path(helper_path).resolve()
        self._opener = opener
        self._signature_verifier = signature_verifier
        self._process_launcher = process_launcher
        self._clock = clock
        self.supported = supported
        self.state_path = self.data_dir / "update-state.json"
        self.update_dir = self.data_dir / "updates"
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._working = False
        self._pending_asset = None
        self._pending_release = None
        self._pending_cancel_path: Optional[Path] = None
        # Chamado por "Instalar agora" para fechar a janela; app.py o define.
        self.quit_callback: Optional[Callable[[], None]] = None
        self._state = self._read_state()
        self._status: dict[str, Any] = {
            "state": "idle" if supported else "unsupported",
            "message": "Verificação automática pronta." if supported else "Atualizações só estão disponíveis na instalação oficial do Atlas.",
            "latest_version": None,
            "release_url": None,
            "error": None,
            "pending": False,
        }
        self._load_previous_result()
        self._purge_stale_update_files()

    def _purge_stale_update_files(self) -> None:
        # Restos de tentativas anteriores (o instalador baixado tem ~330 MB). Um helper ainda em
        # execução mantém o próprio exe bloqueado: a pasta e os sinais dele ficam para a próxima abertura.
        busy = set()
        for stale in self.update_dir.glob("helper-*.exe"):
            try:
                stale.unlink()
            except OSError:
                busy.add(stale.stem.removeprefix("helper-"))
        for folder in self.update_dir.glob("*"):
            if folder.is_dir() and TRANSACTION_ID.fullmatch(folder.name) and folder.name not in busy:
                shutil.rmtree(folder, ignore_errors=True)
        for flag in [*self.data_dir.glob("update-cancel-*"), *self.data_dir.glob("update-relaunch-*")]:
            transaction_id = flag.name.rsplit("-", 1)[-1]
            if TRANSACTION_ID.fullmatch(transaction_id) and transaction_id not in busy:
                try:
                    flag.unlink()
                except OSError:
                    pass

    def _load_previous_result(self) -> None:
        result_path = self.data_dir / "update-result.json"
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as exc:
            logging.warning("Não foi possível ler o resultado da atualização: %s", exc)
            return
        if not isinstance(result, dict):
            logging.warning("Resultado de atualização inválido.")
            return
        result_version = str(result.get("version", ""))
        if result.get("status") == "installed" and result_version == self.current_version:
            self._status.update(
                state="installed",
                message=f"Atlas {result_version} atualizado com sucesso.",
            )
        elif result.get("status") == "failed":
            message = str(result.get("message") or "Falha ao instalar a atualização.")
            self._status.update(state="error", message=message, error=message)
        else:
            return
        try:
            result_path.unlink()
        except OSError as exc:
            logging.warning("Não foi possível limpar o resultado da atualização: %s", exc)

    def _read_state(self) -> dict[str, Any]:
        try:
            value = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                return value
            logging.warning("Arquivo de estado do atualizador inválido; usando padrões.")
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            logging.warning("Não foi possível ler o estado do atualizador: %s", exc)
        return {}

    def _save_state(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix(".tmp")
        payload = {
            "auto_update": self._state.get("auto_update", True),
            "last_attempt": self._state.get("last_attempt"),
            "etag": self._state.get("etag"),
            "cached_release": self._state.get("cached_release"),
        }
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self.state_path)

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                **self._status,
                "current_version": self.current_version,
                "auto_update": self._state.get("auto_update", True) is True,
                "supported": self.supported,
                "last_check": self._state.get("last_attempt"),
                "busy": self._working,
            }

    def set_auto_update(self, enabled: bool) -> dict[str, Any]:
        if not isinstance(enabled, bool):
            raise ValueError("auto_update deve ser booleano.")
        with self._lock:
            self._state["auto_update"] = enabled
            self._save_state()
            if not enabled and self._status.get("pending"):
                self._cancel_pending_locked()
        return self.get_status()

    def cancel_pending(self) -> dict[str, Any]:
        with self._lock:
            self._cancel_pending_locked()
        return self.get_status()

    def _cancel_pending_locked(self) -> None:
        if self._status.get("pending"):
            if self._pending_cancel_path:
                self._pending_cancel_path.write_text("cancel", encoding="ascii")
                self._pending_cancel_path = None
            self._status.update(
                state="postponed",
                message="Atualização adiada. A versão atual continuará funcionando.",
                pending=False,
            )

    def start_daily_check(self) -> None:
        if not self.supported:
            return
        thread = threading.Thread(target=self._delayed_daily_check, name="atlas-update-check", daemon=True)
        thread.start()

    def _delayed_daily_check(self) -> None:
        if self._stop_event.wait(CHECK_DELAY_SECONDS):
            return
        if self._state.get("auto_update", True) is not True:
            return
        last_attempt = self._state.get("last_attempt")
        try:
            last_attempt = float(last_attempt) if last_attempt is not None else 0
        except (TypeError, ValueError):
            last_attempt = 0
        if self._clock() - last_attempt >= CHECK_INTERVAL_SECONDS:
            self.check_now(auto_download=True)

    def check_now(self, *, auto_download: Optional[bool] = None) -> dict[str, Any]:
        if not self.supported:
            return self.get_status()
        with self._lock:
            if self._working or self._status.get("pending"):
                return self.get_status()
            self._working = True
            should_download = (
                self._state.get("auto_update", True) is True
                if auto_download is None
                else auto_download
            )
            self._status.update(
                state="checking",
                message="Verificando a versão estável no GitHub…",
                error=None,
                pending=False,
            )
        threading.Thread(
            target=self._check_worker,
            args=(should_download,),
            name="atlas-update-worker",
            daemon=True,
        ).start()
        return self.get_status()

    def download_pending(self) -> dict[str, Any]:
        if not self.supported:
            return self.get_status()
        with self._lock:
            if self._status.get("pending"):
                return self.get_status()
            if self._working:
                return self.get_status()
            if not self._pending_asset or not self._pending_release:
                raise ValueError("Não há uma atualização disponível para baixar.")
            self._working = True
            asset = dict(self._pending_asset)
            release = dict(self._pending_release)
        threading.Thread(
            target=self._download_worker,
            args=(asset, release),
            name="atlas-update-download",
            daemon=True,
        ).start()
        return self.get_status()

    def install_now(self) -> dict[str, Any]:
        with self._lock:
            if not self._status.get("pending") or not self._pending_cancel_path:
                raise ValueError("Não há uma atualização pronta para instalar.")
            relaunch = self._pending_cancel_path.with_name(
                self._pending_cancel_path.name.replace("update-cancel-", "update-relaunch-", 1)
            )
            relaunch.write_text("relaunch", encoding="ascii")
            self._status.update(
                state="installing",
                message="Fechando o Atlas para instalar; ele abre de novo ao terminar.",
            )
            quit_callback = self.quit_callback
        if quit_callback:
            # Atraso curto para a resposta HTTP chegar à interface antes de fechar.
            threading.Timer(0.8, quit_callback).start()
        return self.get_status()

    def shutdown(self) -> None:
        self._stop_event.set()

    def _check_worker(self, auto_download: bool) -> None:
        try:
            self._state["last_attempt"] = self._clock()
            self._save_state()
            release = self._fetch_latest_release()
            tag = release.get("tag_name", "")
            version = parse_stable_version(tag)
            if (
                not version
                or release.get("draft") is not False
                or release.get("prerelease") is not False
            ):
                self._set_status("error", "A release mais recente não possui uma versão estável válida.")
                return

            current = parse_stable_version(self.current_version)
            if not current:
                self._set_status("error", "A versão instalada não está no formato SemVer esperado.")
                return
            if version <= current:
                self._pending_asset = None
                self._pending_release = None
                self._set_status("up_to_date", f"O Atlas {self.current_version} já é a versão estável mais recente.")
                return

            expected_name = f"Atlas-Setup-{'.'.join(str(part) for part in version)}-x64.exe"
            assets = release.get("assets")
            if not isinstance(assets, list):
                raise UpdateError("A release do GitHub não contém uma lista de assets válida.")
            asset = next(
                (
                    candidate for candidate in assets
                    if isinstance(candidate, dict) and candidate.get("name") == expected_name
                ),
                None,
            )
            if not asset:
                self._pending_asset = None
                self._pending_release = None
                self._status.update(
                    state="installer_unavailable",
                    message=f"A release {tag} não contém o instalador Windows esperado ({expected_name}).",
                    latest_version=".".join(str(part) for part in version),
                    release_url=release.get("html_url"),
                    error=None,
                    pending=False,
                )
                return

            self._validate_asset(asset, tag, expected_name)
            with self._lock:
                self._pending_asset = asset
                self._pending_release = release
                self._status.update(
                    state="available",
                    message=f"Atlas {'.'.join(str(part) for part in version)} disponível.",
                    latest_version=".".join(str(part) for part in version),
                    release_url=release.get("html_url"),
                    error=None,
                    pending=False,
                )
            if auto_download:
                self._download_worker(asset, release, require_auto_update=True)
        except Exception as exc:
            logging.exception("Falha na verificação de atualização")
            self._set_status("error", "Não foi possível verificar a atualização.", str(exc))
        finally:
            with self._lock:
                self._working = False

    def _fetch_latest_release(self) -> dict[str, Any]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "Atlas-Desktop-Updater",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        etag = self._state.get("etag")
        if isinstance(etag, str) and etag:
            headers["If-None-Match"] = etag
        request = urllib.request.Request(LATEST_RELEASE_URL, headers=headers)
        try:
            with self._opener(request, timeout=15) as response:
                raw = response.read(MAX_RELEASE_METADATA_BYTES + 1)
                if len(raw) > MAX_RELEASE_METADATA_BYTES:
                    raise UpdateError("Os metadados da release excederam o limite permitido.")
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict):
                    raise UpdateError("A resposta do GitHub não contém uma release válida.")
                etag_value = response.headers.get("ETag")
                if etag_value:
                    self._state["etag"] = etag_value
                self._state["cached_release"] = data
                self._save_state()
                return data
        except urllib.error.HTTPError as exc:
            if exc.code == 304 and isinstance(self._state.get("cached_release"), dict):
                return self._state["cached_release"]
            raise UpdateError(f"GitHub respondeu com HTTP {exc.code}.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UpdateError("A resposta do GitHub não contém JSON válido.") from exc
        except (OSError, TimeoutError) as exc:
            raise UpdateError(f"Falha de rede ao consultar o GitHub: {exc}") from exc

    @staticmethod
    def _validate_asset(asset: dict[str, Any], tag: str, expected_name: str) -> tuple[str, str]:
        url = asset.get("browser_download_url")
        if not isinstance(url, str) or not _is_allowed_release_asset_url(url, tag, expected_name):
            raise UpdateError("A URL do instalador não pertence à release oficial do Atlas.")
        digest_match = SHA256_PATTERN.fullmatch(str(asset.get("digest", "")))
        if not digest_match:
            raise UpdateError("A release não publicou um SHA-256 verificável para o instalador.")
        size = asset.get("size")
        if type(size) is not int or size <= 0 or size > MAX_INSTALLER_BYTES:
            raise UpdateError("O tamanho do instalador é inválido ou excede o limite permitido.")
        return url, digest_match.group(1).lower()

    def _download_worker(
        self,
        asset: dict[str, Any],
        release: dict[str, Any],
        *,
        require_auto_update: bool = False,
    ) -> None:
        version = parse_stable_version(release.get("tag_name", ""))
        expected_name = f"Atlas-Setup-{'.'.join(str(part) for part in version)}-x64.exe"
        temporary_path = None
        transaction_id = uuid.uuid4().hex
        transaction_dir = self.update_dir / transaction_id
        cancel_path = self.data_dir / f"update-cancel-{transaction_id}"
        final_path = transaction_dir / expected_name
        helper_started = False
        try:
            if require_auto_update and self._state.get("auto_update", True) is not True:
                raise UpdateCancelled("Download cancelado porque as atualizações automáticas foram desativadas.")
            url, expected_digest = self._validate_asset(asset, release["tag_name"], expected_name)
            self._status.update(
                state="downloading",
                message=f"Baixando Atlas {'.'.join(str(part) for part in version)}…",
                error=None,
            )
            transaction_dir.mkdir(parents=True, exist_ok=False)
            fd, temporary_name = tempfile.mkstemp(
                prefix="atlas-update-", suffix=".part", dir=transaction_dir
            )
            temporary_path = Path(temporary_name)
            digest = hashlib.sha256()
            total = 0
            request = urllib.request.Request(
                url,
                headers={"Accept": "application/octet-stream", "User-Agent": "Atlas-Desktop-Updater"},
            )
            with os.fdopen(fd, "wb") as output, self._opener(request, timeout=60) as response:
                final_url = urllib.parse.urlparse(response.geturl())
                if (
                    final_url.scheme != "https"
                    or final_url.hostname not in ALLOWED_REDIRECT_HOSTS
                    or final_url.username is not None
                    or final_url.password is not None
                    or final_url.port not in (None, 443)
                ):
                    raise UpdateError("O download foi redirecionado para um host não permitido.")
                while True:
                    if require_auto_update and self._state.get("auto_update", True) is not True:
                        raise UpdateCancelled(
                            "Download cancelado porque as atualizações automáticas foram desativadas."
                        )
                    chunk = response.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > asset["size"] or total > MAX_INSTALLER_BYTES:
                        raise UpdateError("O instalador baixado excede o tamanho publicado.")
                    digest.update(chunk)
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
            if total != asset["size"]:
                raise UpdateError("O tamanho do instalador baixado não corresponde ao publicado.")
            if digest.hexdigest().lower() != expected_digest:
                raise UpdateError("O SHA-256 do instalador não corresponde ao digest publicado pelo GitHub.")

            if require_auto_update and self._state.get("auto_update", True) is not True:
                raise UpdateCancelled("Download cancelado porque as atualizações automáticas foram desativadas.")
            signature_status = self._signature_verifier(temporary_path)
            if signature_status not in {"Valid", "NotSigned"}:
                raise UpdateError("A assinatura do instalador não passou na validação do Windows.")
            os.replace(temporary_path, final_path)
            temporary_path = None
            with self._lock:
                if require_auto_update and self._state.get("auto_update", True) is not True:
                    raise UpdateCancelled(
                        "Download cancelado porque as atualizações automáticas foram desativadas."
                    )
                self._launch_helper(final_path, expected_digest, cancel_path)
                helper_started = True
                self._pending_cancel_path = cancel_path
                self._status.update(
                    state="scheduled",
                    message="Atualização verificada e agendada; será aplicada quando o Atlas fechar.",
                    latest_version=".".join(str(part) for part in version),
                    release_url=release.get("html_url"),
                    error=None,
                    pending=True,
                    signature_status=signature_status,
                )
        except UpdateCancelled as exc:
            self._set_status("postponed", str(exc))
        except Exception as exc:
            logging.exception("Falha ao baixar ou preparar a atualização")
            self._set_status("error", "A atualização não foi instalada.", str(exc))
        finally:
            if temporary_path and temporary_path.exists():
                try:
                    temporary_path.unlink()
                except OSError:
                    logging.warning("Não foi possível remover o download temporário %s", temporary_path)
            if not helper_started and transaction_dir.exists():
                if final_path.exists():
                    try:
                        final_path.unlink()
                    except OSError:
                        logging.warning("Não foi possível remover o instalador não agendado %s", final_path)
                try:
                    transaction_dir.rmdir()
                except OSError as exc:
                    logging.warning(
                        "Não foi possível remover a pasta temporária %s: %s",
                        transaction_dir,
                        exc,
                    )
            with self._lock:
                self._working = False

    def _launch_helper(self, installer_path: Path, digest: str, cancel_path: Path) -> None:
        if not self.helper_path.is_file():
            raise UpdateError("O helper de instalação não está presente nesta instalação.")
        # O helper roda de uma cópia fora da pasta do app: o instalador precisa
        # sobrescrever Atlas-Updater.exe, e um exe em execução fica bloqueado (código 5).
        helper_copy = self.update_dir / f"helper-{installer_path.parent.name}.exe"
        shutil.copy2(self.helper_path, helper_copy)
        args = [
            str(helper_copy),
            "--installer", str(installer_path),
            "--sha256", digest,
            "--parent-pid", str(os.getpid()),
            "--install-dir", str(self.install_dir),
            "--data-dir", str(self.data_dir),
            "--cancel-file", str(cancel_path),
        ]
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self._process_launcher(args, close_fds=True, creationflags=flags, cwd=str(self.update_dir))

    def _set_status(self, state: str, message: str, error: Optional[str] = None) -> None:
        with self._lock:
            self._status.update(
                state=state,
                message=message,
                error=error,
                pending=False,
            )


def create_installed_update_manager() -> Optional[UpdateManager]:
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return None
    install_dir = Path(sys.executable).resolve().parent
    expected_dir = (config.LOCAL_APP_DATA / "Programs" / "Atlas").resolve()
    # Nome novo na 0.9.5: a 0.9.0 roda o helper antigo (Atlas-Update-Helper.exe) de dentro desta
    # pasta durante a atualização; com outro nome, o instalador não precisa substituir o exe bloqueado.
    helper_path = install_dir / "Atlas-Updater.exe"
    if install_dir != expected_dir or not helper_path.is_file():
        return None
    return UpdateManager(
        current_version=config.VERSION_FILE.read_text(encoding="utf-8").strip(),
        install_dir=install_dir,
        data_dir=config.DATA_ROOT,
        helper_path=helper_path,
    )
