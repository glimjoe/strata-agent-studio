"""A user-owned encryption key for the repository catalog."""

import os
import stat
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken


def credential_directory():
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return data / "strata" / "credentials"


class Credentials:
    def __init__(self, directory, protected, *, key_name="repository-pat.key"):
        self.key_name = key_name
        self.directory = Path(directory)
        self.protected = protected

    def _cipher(self, create):
        if any(self.directory.resolve().is_relative_to(root) for root in self.protected):
            raise ValueError("凭据目录须在代码和状态目录之外")
        if create:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory = os.open(
            self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
        try:
            self._check_mode(directory, 0o700)
            fd = self._open_key(directory, create)
            with os.fdopen(fd, "rb") as key:
                self._check_mode(key.fileno(), 0o600, regular=True)
                return Fernet(key.read(100))
        finally:
            os.close(directory)

    def _open_key(self, directory, create):
        name = self.key_name
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        try:
            return os.open(name, flags, dir_fd=directory)
        except FileNotFoundError:
            if not create:
                raise
        temp = "." + uuid4().hex
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, "wb") as key:
                key.write(Fernet.generate_key())
                key.flush()
                os.fsync(key.fileno())
            try:
                os.link(temp, name, src_dir_fd=directory, dst_dir_fd=directory)
            except FileExistsError:
                pass
        finally:
            os.unlink(temp, dir_fd=directory)
        return os.open(name, flags, dir_fd=directory)

    @staticmethod
    def _check_mode(fd, mode, regular=False):
        info = os.fstat(fd)
        if (
            info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != mode
            or (regular and not stat.S_ISREG(info.st_mode))
        ):
            raise ValueError("凭据目录或密钥权限错误")

    def encrypt(self, pat):
        try:
            return self._cipher(True).encrypt(pat.encode())
        except (OSError, ValueError):
            raise ValueError("无法保存凭据，请检查服务账号的凭据目录与密钥权限") from None

    def decrypt(self, token):
        try:
            return self._cipher(False).decrypt(token).decode()
        except (OSError, ValueError, InvalidToken):
            raise ValueError("无法读取已保存的凭据，请重新录入") from None
