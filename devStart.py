from libs.KG import KG
from libs.LogHandler import LogHandler
import sys
import os

try:
    sys.path.insert(0, os.path.join(os.environ['ANDROID_VIEW_CLIENT_HOME'], 'src'))
except:
    pass

logger = LogHandler.get_logger()

kg = KG('127.0.0.1:5555', 'adb', debug_mode=True)

kg.dev_enter_point()

