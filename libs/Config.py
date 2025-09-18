import configparser
from pathlib import Path

class Config:
    def __init__(self, path="conf/config.ini"):
        self._config = configparser.ConfigParser()
        self._config.read(Path(path))

    @property
    def ldplayer_path(self):
        return self._config.get('paths', "ldplayer_path")

    @property
    def ldplayer_backup_path(self):
        return self._config.get('paths', "ldplayer_backup_path")

    @property
    def sqlite_db_path(self):
        return self._config.get('paths', "sqlite_db_path")

    @property
    def adb_path(self):
        return self._config.get('paths', "adb_path")

    @property
    def debug(self):
        return self._config.getboolean('general', "debug")


config = Config()