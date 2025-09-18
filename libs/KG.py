import subprocess
from asyncio import sleep
from wsgiref.util import request_uri
from xmlrpc.client import Boolean

from com.dtmilano.android.viewclient import ViewClient
import logging
import cv2
import numpy as np
import os
import sys
import glob
import time
from PIL import Image
import inspect
import hashlib
import random
import xml.etree.ElementTree
from time import gmtime, strftime

from pyparsing import White


class KG:
    """Automates interactions with a mobile game using ADB and computer vision.

    Attributes:
        LOG_DIR (str): Directory for storing log files and snapshots.
        adb_serial (str): Serial number of the ADB device.
        device (ViewClient): Connection to the Android device.
        file_name_prefix (str): Unique prefix for log files based on ADB serial.
        snapshot_counter (int): Counter for naming snapshot files.
        last_snapshot_name (str): Path to the last saved snapshot.
    """

    LOG_DIR = 'logs'
    ADB = ''

    file_name_prefix = ''
    adb_serial = None
    device = None
    last_snapshot_name = ''
    snapshot_counter = 0
    debug_mode = False

    def __init__(self, adb_serial, adb_path, debug_mode = False):
        self.file_name_prefix = hashlib.md5(adb_serial.encode('utf-8')).hexdigest()
        self.adb_serial = adb_serial
        self.ADB = adb_path
        self.snapshot_counter = 0
        self.__clear_logs()
        self.debug_mode = debug_mode

    def __adb_connect(self):
        logging.info('Connecting to %s' % self.adb_serial)

        if not self.__adb_connect_with_attempts():
            logging.warning('Can''t connect to adb %s' % self.adb_serial)
            raise Exception('Can''t connect to adb')

        subprocess.run(self.ADB + ' -s %s wait-for-device' % self.adb_serial, check=True)

        time.sleep(2)

    def __adb_connect_with_attempts(self, attempts = 5, delay = 10):
        #subprocess.run(self.ADB + ' disconnect -s %s' % self.adb_serial, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        for i in range(1, attempts + 1):
            logging.info(f"Attempt {i} of {attempts}")
            result = subprocess.run(
                [self.ADB, "connect", self.adb_serial],
                capture_output=True,  # Capture stdout and stderr
                text=True,  # Return output as strings, not bytes
                check=True,  # Raise CalledProcessError if the command fails
                shell=False  # Safer, no shell injection risk
            )

            if "connected to" in result.stdout:
                logging.info(f"Connected to {self.adb_serial}")
                return True

            time.sleep(delay)
        logging.info(f"Failed to connect to {self.adb_serial} after {attempts} attempts")

        return False

    def __adb_open_app(self):
        logging.info('Waiting device ready')
        #self.__adb_for_device_ready()
        logging.info('Opening app')
        subprocess.run(self.ADB + ' -s %s shell am start -n com.tap4fun.odin.kingdomguard/com.tap4fun.framework.activity.MainPlayerActivity' % self.adb_serial, check=True)

    def __adb_for_device_ready(self, timeout=60):

        adb_cmd = [self.ADB +  ' -s %s' % self.adb_serial]
        start = time.time()

        while time.time() - start < timeout:
            try:
                # --- Check sys.boot_completed ---
                boot_completed = subprocess.check_output(
                    adb_cmd + ["shell", "getprop", "sys.boot_completed"],
                    stderr=subprocess.STDOUT
                ).decode().strip()

                if boot_completed != "1":
                    time.sleep(2)
                    continue

                # --- Check boot animation stopped ---
                bootanim = subprocess.check_output(
                    adb_cmd + ["shell", "getprop", "init.svc.bootanim"],
                    stderr=subprocess.STDOUT
                ).decode().strip()

                if bootanim != "stopped":
                    time.sleep(2)
                    continue

                # --- Check if launcher is active (optional but safe) ---
                win_info = subprocess.check_output(
                    adb_cmd + ["shell", "dumpsys", "window", "windows"],
                    stderr=subprocess.STDOUT
                ).decode(errors="ignore")

                if "launcher" in win_info.lower() or "Launcher" in win_info:
                    logging.info("✅ Device is fully ready")
                    return True

            except subprocess.CalledProcessError:
                # Device might not be ready for ADB yet
                pass

            logging.info("⏳ Waiting for device to finish booting...")
            time.sleep(2)

        raise TimeoutError("Device did not become ready within timeout")

    def __get_view_client(self, tries=3) -> ViewClient:
        i = 0
        while i < tries:
            i = i + 1
            try:
                vc = ViewClient(self.device, self.adb_serial)
                return vc
            except ValueError:
                logging.warning('Can not get view client, try # %d' % i)
                time.sleep(3)
                pass

        raise Exception('Can not get view client')



    def dev_enter_point(self):
        """
        Используется для разработки новых модулей
        :return:
        """
        self.__adb_connect()
        self.__adb_open_app()

        self.device, s = ViewClient.connectToDeviceOrExit(serialno=self.adb_serial)


        self.__kg_initial_load()
        self.__kg_help_everyone()
        # Активировать Авто-ралли
        self.__kg_auto_rally()


    def rally_enter_point(self):
        """
        Используется для ралли
        :return:
        """
        self.__adb_connect()
        self.__adb_open_app()

        try:
            self.device, s = ViewClient.connectToDeviceOrExit(serialno=self.adb_serial)

            # 1. Ждем стартовую страницу
            self.__kg_initial_load()

            # 2. Запрос на ресурсы альянса
            self.__kg_request_resource_help()

            # 7. Активировать Авто-ралли
            self.__kg_auto_rally()

            # 9. Bounty Hall
            self.__kg_bounty_hall()

            self.__summon_lava()

            # Rally
            self.rally()

        except:
            print("Unexpected error:", sys.exc_info()[0])
            raise

        finally:
            os.system('adb disconnect %s' % self.adb_serial)
            # Очищаем все картинки
            self.__clear_logs()
            pass

    def rally_exclusively_enter_point(self):
        """
        Используется для ралли
        :return:
        """
        self.__adb_connect()
        self.__adb_open_app()

        try:
            self.device, s = ViewClient.connectToDeviceOrExit(serialno=self.adb_serial)

            # 1. Ждем стартовую страницу
            self.__kg_initial_load()

            # Активировать Авто-ралли
            self.__kg_auto_rally()

            # Rally
            self.rally()

        except:
            print("Unexpected error:", sys.exc_info()[0])
            raise

        finally:
            os.system('adb disconnect %s' % self.adb_serial)
            # Очищаем все картинки
            self.__clear_logs()
            pass

    def main_enter_point(self):
        self.__adb_connect()
        self.__adb_open_app()

        try:
            self.device, s = ViewClient.connectToDeviceOrExit(serialno=self.adb_serial)

            # 1. Ждем стартовую страницу
            self.__kg_initial_load()

            # 2. Запрос на ресурсы альянса
            self.__kg_request_resource_help()

            # 5. Сбор ежечасного золота
            self.__kg_collect_gold()

            self.__kg_help_everyone()
            self.__kg_collect_mail()

            # 13. Buy heroes
            self.__kg_buy_heroes()

            # 12. Dimensional Tunnel mines
            self.__kg_tunnel_mine()

            # 3. Получить бонус за дракона
            self.__kg_collect_dragon_bonus()

            # 4. Сбор бонусов альянса
            self.__kg_collect_alliance_bonuses()



            # 6. Ответить на все запросы помощи альянса
            self.__kg_response_resource_help()

            # 7. Активировать Авто-ралли
            self.__kg_auto_rally()

            # 8. Донат в технологии
            self.__kg_tech_donate()

            # 9. Bounty Hall
            self.__kg_bounty_hall()

            # 11. Alliance store purchase
            self.__kg_alliance_store()

            # 12. Dimensional Tunnel mines
            self.__kg_tunnel_mine()

            # 13. Buy heroes
            self.__kg_buy_heroes()

            # 16. Сбор бонусов территории
            self.__kg_alliance_territory_bonus()


            # 14. Покупка в магазине шахт
            self.__kg_tunnel_buy_in_store()

            # 14. Покупка в магазине шахт
            self.__broken_land()

            # 15. Сбор наград за достижения альянса
            self.__kg_alliance_challenge()

            # 10. Daily Event Prizes
            self.__kg_daily_event_prizes()

            self.__dragon_event_store_buy()

            self.__lava_cave()

            # Rally
            self.rally()


        except:
            print("Unexpected error:", sys.exc_info()[0])
            raise
        finally:
            os.system('adb disconnect %s' % self.adb_serial)
            # Очищаем все картинки
            self.__clear_logs()
        pass

    def __clear_logs(self):
        files = glob.glob(self.LOG_DIR + '/' + self.file_name_prefix + '*')
        for f in files:
            os.remove(f)

    def __kg_initial_load(self) -> True:

        time.sleep(10)
        vc = self.__get_view_client()

        attempt = 0
        while True:
            logging.info('Detecting main screen')

            attempt = attempt + 1
            if attempt > 15:
                raise RuntimeError('To much attempts to start a script')

            if self.__kg_search_image(self.__make_snapshot(), 'CloseInitialBanner.png', vc):
                logging.info('Initial banner found')
                time.sleep(13)

                if self.__kg_search_image(self.__make_snapshot(), 'CloseInitialBanner.png', vc):
                    logging.info('Initial secondary banner 2 found')

                time.sleep(13)
                if self.__kg_search_image(self.__make_snapshot(), 'CloseInitialBanner.png', vc):
                    logging.info('Initial third banner 2 found')
                    time.sleep(13)

                #return True

            screenshot_pil = self.__make_snapshot()
            width_image, height_image = screenshot_pil.size

            if width_image != 540:
                logging.info('Image resolution wrong %d' % width_image)
                time.sleep(5)
                continue

            if self.__kg_is_mains_screen_loaded_by_stone(screenshot_pil):
                logging.info('Main screen detected')
                time.sleep(1)

                for _ in range(2):
                    #img_rgb = cv2.imread(screenshot_f_name)
                    img_rgb = cv2.cvtColor(np.array(screenshot_pil), cv2.COLOR_RGB2BGR)
                    template = cv2.imread('cvsamples/CloseInitialBanner.png')
                    w, h = template.shape[:-1]

                    res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)
                    threshold = .8
                    loc = np.where(res >= threshold)

                    vc = self.__get_view_client()

                    if len(loc) > 0:
                        logging.info('Main screen with banner detected')
                        for pt in zip(*loc[::-1]):  # Switch columns and rows
                            cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
                            vc.touch(pt[0] + h // 2, pt[1] + w // 2)
                            logging.info('Close button was founded')
                            break

                    if self.debug_mode:
                        cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                                + '1.0.close.initial.banner.highlighted.png', img_rgb)

                    time.sleep(4)

                    self.__kg_search_image(self.__make_snapshot(), 'CloseInitialBanner.png', vc)
                    time.sleep(2)
                    self.__kg_search_image(self.__make_snapshot(), 'CloseExtraInitialBanner.png', vc)

                    time.sleep(2)
                return True

            # Иногда появляется кнопка "Обновить" на изначальном экране
            self.__kg_search_image(screenshot_pil, 'Initial.Screen.Update.png', vc)

            # Если вылетело из приложения на этапе загрузки
            self.__kg_search_image(screenshot_pil, 'launch.app.icon.png', vc)

            sp = self.__make_snapshot()
            self.__kg_search_image(sp, 'CloseInitialBanner.png', vc)
            self.__kg_search_image(sp, 'CloseExtraInitialBanner.png', vc)

            logging.info('Main screen is not detected')
            time.sleep(10)

    def __kg_is_mains_screen_loaded_by_stone(self, screenshot_pil) -> bool:
        i_list = self.__kg_search_image(screenshot_pil, 'Stone.png')

        if i_list is None:
            return False
        else:
            return True

    # Найти изображение и кликнуть на него (если задан последний параметр)
    def __kg_search_image(self, source_pil, to_find_image, vc=None, no_delay=False,
                          touch_coordinate_correction=None, threshold=None):
        if touch_coordinate_correction is None:
            touch_coordinate_correction = [0, 0]

        if threshold is None:
            threshold = .8

        #img_rgb = cv2.imread(source_file_name)
        img_rgb = cv2.cvtColor(np.array(source_pil), cv2.COLOR_RGB2BGR)

        template = cv2.imread('cvsamples/%s' % to_find_image)
        w, h = template.shape[:-1]

        res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)

        loc = np.where(res >= threshold)
        if len(loc) > 0:
            for pt in zip(*loc[::-1]):  # Switch columns and rows
                cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
                logging.info('Image %s was founded' % to_find_image)
                if self.debug_mode:
                    cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                            + 'highlighted%s' % to_find_image, img_rgb)

                if vc is not None:
                    vc.touch(pt[0] + h // 2 + touch_coordinate_correction[0],
                             pt[1] + w // 2 + touch_coordinate_correction[1])
                    logging.info('touch coordinates: ' + str(pt[0] + h // 2 + touch_coordinate_correction[0]) + ' : '
                                 + str(pt[1] + w // 2 + touch_coordinate_correction[1]))

                if no_delay is False:
                    time.sleep(1)

                return [pt[0] + h // 2, pt[1] + w // 2]

        else:
            logging.error('Image was not founded')
            return None

    def __kg_help_everyone (self) -> bool:
        logging.info('Helping everyone')
        vc = self.__get_view_client()

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Help.Everyone.png', vc):
            logging.info('Helping everyone success')
            time.sleep(1)

        return True


    def __kg_collect_mail (self) -> bool:
        logging.info('Collecting mail')
        vc = self.__get_view_client()

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Mail.png', vc):
            logging.info('Icon of Mail was founded')
            time.sleep(1)

            self.__kg_search_image(self.__make_snapshot(), 'Mail.Claim.png', vc)
            time.sleep(1)

            self.__kg_search_image(self.__make_snapshot(), 'Mail.Community.png', vc)
            time.sleep(2)

            self.__kg_search_image(self.__make_snapshot(), 'Mail.Claim.png', vc)
            time.sleep(1)

            self.__kg_search_image(self.__make_snapshot(), 'Mail.System.png', vc)
            time.sleep(2)

            self.__kg_search_image(self.__make_snapshot(), 'Mail.Claim.png', vc)
            time.sleep(1)

        else:
            logging.info('Icon of Mail was not founded')
            return False

        self.__kg_click_back_button()

        return True

    '''
    2.0. Запрашивает новые ресурсы у других членов альянса
    '''
    def __kg_request_resource_help_resource(self, resource_name) -> bool:
        vc = self.__get_view_client()

        logging.info('Request resources %s from alliance members' % resource_name)

        if self.__kg_search_image(self.__make_snapshot(), '%s.png'  % resource_name, vc, touch_coordinate_correction = [10, 0]):
            logging.info('Icon of %s was founded' % resource_name)
        else:
            logging.error('Request resources from alliance members. %s was not founded' % resource_name)
            return False

        time.sleep(1)

        # Проверяем, нет ли предложения использовать construction items

        if self.__kg_search_image(self.__make_snapshot(), 'Resource.Help.Use.Construction.Items.png', vc):
            logging.info('Icon of use construction items was founded')
            time.sleep(2)

            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tavern.Buy.Amount.png', vc):
                time.sleep(1)

                os.system('adb -s %s shell input text 10000' % self.adb_serial)
                os.system('adb -s %s shell input keyevent 66' % self.adb_serial)

                time.sleep(1)
                self.__kg_search_image(self.__make_snapshot(), 'Resource.Help.Use.Construction.Items.Use.Items.png', vc)
                time.sleep(1)

                self.__kg_search_image(self.__make_snapshot(), 'Resource.Help.Use.Construction.Items.Use.Items.Confirm.png', vc)
                time.sleep(1)


            self.__kg_search_image(self.__make_snapshot(), 'Close.X.Button.png', vc)
            time.sleep(1)
        # End Проверяем, нет ли предложения использовать construction items

        #scroll on stones
        if resource_name == 'Stone':
            logging.info('Scrolling list')
            time.sleep(1)
            vc.swipe(100, 400, 100, 200)
            time.sleep(2)


        # Далее находим кнопку и жмем на нее
        if self.__kg_search_image(self.__make_snapshot(), 'RequestHelp.png', vc):
            logging.info('Request resources %s. Button founded' % resource_name)
            time.sleep(2)

        else:
            logging.error('Request resources %s. Button was not founded' % resource_name)

        self.__kg_search_image(self.__make_snapshot(), 'Alliance.Help.Close.Banner.png', vc)
        time.sleep(2)


    def __kg_request_resource_help(self):
        vc = self.__get_view_client()
        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Help.Everyone.png', vc)
        time.sleep(2)

        self.__kg_request_resource_help_resource('Stone')
        self.__kg_request_resource_help_resource('Wood')
        self.__kg_request_resource_help_resource('Iron')

    def __kg_open_castle_view(self):
        vc = self.__get_view_client()

        #screenshot_f_name = self.__make_snapshot()

        # Ищем значок крепости
        #img_rgb = cv2.imread(screenshot_f_name)
        img_rgb = cv2.cvtColor(np.array(self.__make_snapshot()), cv2.COLOR_RGB2BGR)
        template = cv2.imread('cvsamples/Menu.Castle.png')
        w, h = template.shape[:-1]

        res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)
        threshold = .8
        loc = np.where(res >= threshold)

        for pt in zip(*loc[::-1]):  # Switch columns and rows
            cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
            vc.touch(pt[0] + h // 2, pt[1] + w // 2)
            logging.info('Icon of Castle was founded')
            break

        if self.debug_mode:
            cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                    + 'castle.view.highlighted.png', img_rgb)

    def __kg_open_towers_view(self):
        vc = self.__get_view_client()

        #screenshot_f_name = self.__make_snapshot()

        # Ищем значок крепости
        #img_rgb = cv2.imread(screenshot_f_name)
        img_rgb = cv2.cvtColor(np.array(self.__make_snapshot()), cv2.COLOR_RGB2BGR)

        template = cv2.imread('cvsamples/Menu.Towers.png')
        w, h = template.shape[:-1]

        res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)
        threshold = .8
        loc = np.where(res >= threshold)

        for pt in zip(*loc[::-1]):  # Switch columns and rows
            cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
            vc.touch(pt[0] + h // 2, pt[1] + w // 2)
            logging.info('Icon of Towers was founded')
            break

        if self.debug_mode:
            cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                    + 'tower.view.highlighted.png', img_rgb)

    def __kg_open_alliance_view(self):
        vc = self.__get_view_client()

        # Ищем значок крепости
        #img_rgb = cv2.imread(screenshot_f_name)
        img_rgb = cv2.cvtColor(np.array(self.__make_snapshot()), cv2.COLOR_RGB2BGR)

        template = cv2.imread('cvsamples/Menu.Alliance.png')
        w, h = template.shape[:-1]

        res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)
        threshold = .8
        loc = np.where(res >= threshold)

        for pt in zip(*loc[::-1]):  # Switch columns and rows
            cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
            vc.touch(pt[0] + h // 2, pt[1] + w // 2)
            logging.info('Icon of Towers was founded')
            break

        if self.debug_mode:
            cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                    + 'tower.view.highlighted.png', img_rgb)

    def __kg_click_back_button(self):
        vc = self.__get_view_client()

        #screenshot_f_name = self.__make_snapshot()

        # Ищем значок крепости
        #img_rgb = cv2.imread(screenshot_f_name)
        img_rgb = cv2.cvtColor(np.array(self.__make_snapshot()), cv2.COLOR_RGB2BGR)

        template = cv2.imread('cvsamples/Menu.Back.Button.png')
        w, h = template.shape[:-1]

        res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)
        threshold = .8
        loc = np.where(res >= threshold)

        for pt in zip(*loc[::-1]):  # Switch columns and rows
            cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
            vc.touch(pt[0] + h // 2, pt[1] + w // 2)
            logging.info('Icon of Menu.Back.Button was founded')
            break

        if self.debug_mode:
            cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                    + 'Menu.Back.Button.highlighted.png', img_rgb)

    def __kg_collect_dragon_bonus(self):
        # Сначала выходим на страницу обзора крепости
        vc = self.__get_view_client()

        logging.info('Dragon bonus collect')

        self.__kg_open_castle_view()

        time.sleep(4)

        screenshot_f_name = self.__make_snapshot()

        # Ищем значок подарка
        #img_rgb = cv2.imread(screenshot_f_name)
        img_rgb = cv2.cvtColor(np.array(self.__make_snapshot()), cv2.COLOR_RGB2BGR)
        template = cv2.imread('cvsamples/DragonGift.png')
        w, h = template.shape[:-1]

        res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)
        threshold = .8
        loc = np.where(res >= threshold)

        if len(loc) > 0:
            for pt in zip(*loc[::-1]):  # Switch columns and rows
                cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
                vc.touch(pt[0] + h // 2, pt[1] + w // 2)
                logging.info('Icon of Dragon gift was founded')
                break

        else:
            logging.info('Icon of Dragon gift was not founded')

        if self.debug_mode:
            cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                    + '3.3.Dragon.Gift.highlighted.png', img_rgb)

        time.sleep(1)

        screenshot_f_name = self.__make_snapshot()

        # Ищем кнопку Подтвердить
        #img_rgb = cv2.imread(screenshot_f_name)
        img_rgb = cv2.cvtColor(np.array(self.__make_snapshot()), cv2.COLOR_RGB2BGR)
        template = cv2.imread('cvsamples/Confirm.png')
        w, h = template.shape[:-1]

        res = cv2.matchTemplate(img_rgb, template, cv2.TM_CCOEFF_NORMED)
        threshold = .8
        loc = np.where(res >= threshold)

        if len(loc) > 0:
            for pt in zip(*loc[::-1]):  # Switch columns and rows
                cv2.rectangle(img_rgb, pt, (pt[0] + h, pt[1] + w), (0, 0, 255), 2)
                vc.touch(pt[0] + h // 2, pt[1] + w // 2)
                logging.info('Confirm button was founded')
                break

        else:
            logging.info('Confirm button was not be founded')

        if self.debug_mode:
            cv2.imwrite('logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[1].function
                    + '3.5.Confirm.Button.highlighted.png', img_rgb)

        time.sleep(1)

        screenshot_f_name = self.__make_snapshot()

        self.__kg_open_towers_view()

    def __kg_collect_alliance_bonuses(self):
        time.sleep(1)

        vc = self.__get_view_client()

        logging.info('Collect alliance bonuses')

        self.__kg_open_alliance_view()
        time.sleep(1)

        # Меню Альянс -> Подарки
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Gifts.png', vc):

            # Ищем значок "Собрать все"
            self.__kg_search_image(self.__make_snapshot(), 'ClaimAll.png', vc)

            # Ищем кнопку подтверждения
            self.__kg_search_image(self.__make_snapshot(), 'Confirm.Alliance.Gifts.png', vc)

            # Собираем также сундуки

            # Ищем значок "Собрать все"
            self.__kg_search_image(self.__make_snapshot(), 'Alliance.Chest.png', vc)

            # Ищем кнопку подтверждения
            self.__kg_search_image(self.__make_snapshot(), 'Confirm.Alliance.Gifts.png', vc)

            self.__kg_click_back_button()

        else:
            logging.error('Icon of Alliance gifts was not founded')

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
    Сбор золота
    '''

    def __kg_collect_gold(self):
        time.sleep(1)

        vc = self.__get_view_client()

        logging.info('Collect gold bonuses')

        self.__kg_open_castle_view()
        time.sleep(4)

        if self.__kg_search_image(self.__make_snapshot(), 'Resource.Mine.png', vc):
            logging.error('Resource.Mine was found')
            time.sleep(1)
            # Ищем значок "Собрать все"
            self.__kg_search_image(self.__make_snapshot(), 'Get.3x.Gold.png', vc)
            time.sleep(1)
            self.__kg_search_image(self.__make_snapshot(), 'Resource.Mine.Confirm.png', vc)
            time.sleep(1)
            self.__kg_search_image(self.__make_snapshot(), 'Close.X.Button.png', vc)

            time.sleep(1)
        else:
            logging.error('Resource.Mine was not found')

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
    6. Ответить на запросы помощи
    '''

    def __kg_response_resource_help(self):
        time.sleep(1)

        vc = self.__get_view_client()

        logging.info('Response on help alliance request')

        self.__kg_open_alliance_view()
        time.sleep(1)

        # Меню Альянс -> Подарки
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Gifts.png', vc):

            # Переключаем меню
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Gifts.Help.png', vc)

            # Ищем значок Help all
            self.__kg_search_image(self.__make_snapshot(), 'Alliance.Requests.Help.All.png', vc)

            self.__kg_click_back_button()

        else:
            logging.error('Icon of Alliance gifts was not founded')

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
    7. Активировать авто-ралли
    '''

    def __kg_auto_rally(self):
        time.sleep(1)

        vc = self.__get_view_client()

        logging.info('Auto Rally Activating')

        self.__kg_open_alliance_view()
        time.sleep(3)

        # Меню Альянс -> Подарки
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.War.png', vc):

            time.sleep(3)
            # Переключаем меню
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.War.Section.War.png', vc)

            # Ищем значок Авто-ралли
            # Если найдена неактивное авто-ралли, активируем его
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.War.Section.War.Auto.Rally.png', vc):
                screenshot_f_name = self.__make_snapshot()
                self.__kg_search_image(screenshot_f_name, 'Menu.Alliance.War.Section.War.Auto.Rally.Activate.png', vc)
                self.__kg_search_image(screenshot_f_name, 'Close.X.Button.png', vc)

            self.__kg_click_back_button()

        else:
            logging.error('Icon of Alliance War was not founded')

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
    8. Донаты в технологии
    '''

    def __kg_tech_donate(self):
        time.sleep(1)

        vc = self.__get_view_client()

        logging.info('Alliance tech donating Activating')

        self.__kg_open_alliance_view()
        time.sleep(1)

        # Меню Альянс -> tech
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Tech.png', vc):

            time.sleep(3)
            vc.swipe(100, 400, 80, 10)
            vc.swipe(100, 400, 80, 10)
            vc.swipe(100, 400, 80, 10)
            vc.swipe(100, 400, 80, 10)

            time.sleep(2)

            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Tech.Unlimited.png', vc)

            screenshot_f_name = self.__make_snapshot()

            for n in range(25):
                self.__kg_search_image(screenshot_f_name, 'Menu.Alliance.Tech.Unlimited.Donate.png', vc, True)

            self.__kg_search_image(screenshot_f_name, 'Close.X.Button.png', vc)

            self.__kg_click_back_button()

        else:
            logging.error('Icon of Alliance War was not founded')

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
    9. Bounty Hall
    '''

    def __kg_bounty_hall(self):
        time.sleep(1)

        vc = self.__get_view_client()

        self.__kg_open_castle_view()
        time.sleep(1)

        self.__make_snapshot()

        vc.swipe(100, 50, 100, 400)
        time.sleep(3)

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Bounty.Hall.png', vc)

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Bounty.Hall.Complete.All.png', vc)

        self.__kg_search_image(self.__make_snapshot(), 'Close.X.Button.png', vc)

        # Join all again
        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Bounty.Hall.Join.All.png', vc)
        time.sleep(1)

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Bounty.Hall.Start.All.png', vc)
        time.sleep(1)

        self.__kg_click_back_button()
        time.sleep(1)

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
    10. Daily Event Prizes
    '''

    def __kg_daily_event_prizes(self):
        time.sleep(1)

        vc = self.__get_view_client()

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Special.Events.png', vc):
            logging.info('Special event menu was found')
        else:
            logging.error('Special event menu was not found')
            return

        time.sleep(4)

        self.__make_snapshot()

        vc.swipe(390, 93, 120, 93)
        time.sleep(1)
        vc.swipe(390, 93, 120, 93)
        time.sleep(1)
        vc.swipe(390, 93, 120, 93)
        time.sleep(1)
        vc.swipe(390, 93, 120, 93)
        time.sleep(1)
        vc.swipe(390, 93, 120, 93)
        time.sleep(2)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Special.Events.Free.Rewards.png', vc):
            time.sleep(2)
            vc.swipe(100, 800, 100, 400)
            time.sleep(1)

            # Не останавливаемся, пока все призы не соберем
            while self.__kg_search_image(self.__make_snapshot(), 'Menu.Special.Events.Free.Rewards.Claim.png', vc):
                time.sleep(1)
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Special.Events.Free.Rewards.Claim.Skip.png', vc)

                time.sleep(2)
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Special.Events.Free.Rewards.Confirm.png', vc)

                time.sleep(1)
                self.__make_snapshot()

        self.__kg_click_back_button()
        time.sleep(1)

    '''
    11. Alliance store purchase
    '''

    def __kg_alliance_store(self):
        time.sleep(1)

        vc = self.__get_view_client()

        self.__kg_open_alliance_view()
        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Store.png', vc):

            for n in range(2):
                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Store.Castle.png', vc):
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Store.Buy.png', vc)
                    time.sleep(1)

            self.__kg_search_image(self.__make_snapshot(), 'Close.X.Button.png', vc)

        self.__kg_click_back_button()
        time.sleep(1)

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
    12. Dimensional Tunnel mines
    '''

    def __kg_tunnel_mine(self):
        time.sleep(1)

        vc = self.__get_view_client()

        self.__kg_open_castle_view()
        time.sleep(1)

        vc.swipe(100, 400, 100, 10)
        time.sleep(1)
        vc.swipe(100, 400, 100, 10)
        time.sleep(1)
        vc.swipe(100, 400, 100, 10)
        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.png', vc):
            time.sleep(2)

            # Внутри шахты
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Normal.Mines.png', vc):

                self.__make_snapshot()

                # 1. Снимаем с работ уже занятых персонажей
                busy_position = [[70, 880], [70, 880], [70, 880], [70, 880], [70, 880]]
                for target_coordinate in busy_position:
                    logging.info('Remove from work in tunnel at [%d, %d]', target_coordinate[0], target_coordinate[1])

                    vc.touch(target_coordinate[0], target_coordinate[1])
                    time.sleep(1)

                    self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Normal.Mines.Return.png', vc)
                    time.sleep(1)

                # 2. Ставим на новые работы
                iterations = 5
                while iterations > 0:
                    iterations = iterations - 1
                    time.sleep(1)

                    if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Normal.Mines.Empty.Spot.png',
                                              vc):

                        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Normal.Mines.Attack.png',
                                                  vc):
                            time.sleep(1)
                            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Normal.Mines.Depart.png',
                                                   vc)

                        else:
                            logging.error('Tunnels. No attack button found')

                    else:
                        iterations = iterations + 1
                        # Нужно нажать на кнопку поиска

                        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Normal.Mines.Search.png', vc)

                time.sleep(1)
                self.__kg_click_back_button()
                time.sleep(1)

            self.__kg_click_back_button()
            time.sleep(1)

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
        13. Покупка героев
        Только покупаем. Не используем, так как в использовании никакого смысла
    '''

    def __kg_buy_heroes(self):
        time.sleep(1)

        vc = self.__get_view_client()

        self.__kg_open_castle_view()
        # Летающий дракон мешается
        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tavern.png', vc):
            time.sleep(1)

            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tavern.Buy.png', vc):
                time.sleep(1)
                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tavern.Buy.Amount.png', vc):
                    time.sleep(1)

                    os.system('adb -s %s shell input text 10000' % self.adb_serial)
                    os.system('adb -s %s shell input keyevent 66' % self.adb_serial)

                    time.sleep(1)
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tavern.Buy.Confirm.png', vc)

                time.sleep(1)
                self.__kg_search_image(self.__make_snapshot(), 'Close.X.Button.png', vc)

            # Жмем кнопку назад
            time.sleep(1)
            self.__kg_click_back_button()

        self.__kg_open_towers_view()
        time.sleep(1)

    '''
        14. Покупка В магазине Шахт
    '''

    def __kg_tunnel_buy_in_store(self):
        time.sleep(1)

        vc = self.__get_view_client()

        self.__kg_open_castle_view()
        time.sleep(1)

        vc.swipe(100, 400, 80, 10)
        time.sleep(1)
        vc.swipe(100, 400, 80, 10)
        time.sleep(1)
        vc.swipe(100, 400, 80, 10)
        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.png', vc):

            self.__kg_tunnel_rewards()

            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.png', vc):
                time.sleep(1)

                self.__kg_tunnel_buy_in_store_daily()
                time.sleep(1)
                self.__kg_tunnel_buy_in_store_weekly()

                self.__kg_click_back_button()
                time.sleep(1)

                # Нажать кнопку назад
                # os.system('adb -s %s shell input keyevent 4' % self.adb_serial)

            self.__kg_click_back_button()
            time.sleep(1)

            self.__kg_click_back_button()
            time.sleep(1)

        self.__kg_open_towers_view()
        time.sleep(1)

    def __kg_tunnel_rewards(self):
        vc = self.__get_view_client()
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Rewards.png', vc):
            time.sleep(1)
            for n in range(7):
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Rewards.Confirm.png', vc)
                time.sleep(1)

    def __kg_tunnel_buy_in_store_daily(self):
        vc = self.__get_view_client()
        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Daily.png', vc)

        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Daily.Dragon.Gold.png', vc):
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(6)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Daily.Dragon.Purple.png', vc):
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(6)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Daily.Dragon.Blue.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(6)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Daily.Dragon.Green.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Daily.Hammer.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Daily.Reagent.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(1)

    def __kg_tunnel_buy_in_store_weekly(self):
        vc = self.__get_view_client()
        self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Weekly.png', vc)

        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Weekly.Card.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(6)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Weekly.Dragon.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(6)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Weekly.Hammer.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(6)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Weekly.Reagent.png', vc):
            self.__kg_tunnel_buy_in_store_custom_amount()
            # Случай, когда не хватает денег
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)
            time.sleep(6)

    def __kg_tunnel_buy_in_store_custom_amount(self):
        vc = self.__get_view_client()

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tavern.Buy.Amount.png', vc):
            time.sleep(1)
            os.system('adb -s %s shell input text 10000' % self.adb_serial)
            os.system('adb -s %s shell input keyevent 66' % self.adb_serial)
            time.sleep(1)
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Castle.Tunnel.Store.Buy.png', vc)

    def __make_snapshot(self):
        """
        Делаем скриншот и записываем его на диск
        :return:
        """
        self.last_snapshot_name = 'logs/' + self.file_name_prefix + str(self.snapshot_counter) + inspect.stack()[
            1].function + '.png'
        self.snapshot_counter = self.snapshot_counter + 1
        # todo Протестировать
        img = self.device.takeSnapshot(reconnect=True)
        #img = self.device.takeSnapshot()

        if self.debug_mode:
            img.save(self.last_snapshot_name, 'PNG')

        return img

    def rally(self):
        time.sleep(1)
        vc = self.__get_view_client()
        self.__kg_open_world_view()

        self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Destroyed.Notification.png', vc)

        iteration = 0

        for n in range(7):
            iteration = iteration + 1
            if (self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.png', vc)):
                # Выбираем нужную вкладку
                self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.Rally.png', vc)
                time.sleep(1)

                # Если нашли дьяволов
                if self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.Rally.Devil.png', vc):
                    time.sleep(1)
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.Rally.Search.png', vc)
                    time.sleep(3)

                    devil_guards = [
                        [105, 459],
                        [270, 333],
                        [134, 606],
                        [393, 605],
                        [450, 460]
                    ]

                    devil_coord = [265, 444]

                    for guard in devil_guards:
                        vc.touch(guard[0], guard[1])
                        time.sleep(2)
                        self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.Rally.Devil.Attack.png', vc)
                        time.sleep(3)
                        self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.Depart.png', vc)

                    # и самого дьявола
                    vc.touch(devil_coord[0], devil_coord[1])
                    time.sleep(3)
                    if self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.png', vc):
                        time.sleep(3)
                        self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.Depart.png', vc)
                        time.sleep(1)
                    # For devil we don't need to repeat 7 times
                    # one time only
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.Rally.Search.png', vc)
                    time.sleep(1)

                    vc.touch(270, 460)
                    time.sleep(3)
                    if self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.png', vc):
                        time.sleep(3)
                        self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.Depart.png', vc)
                        time.sleep(1)

                    break
                else:
                    '''
                    Дьявола не нашли, отправляем обычное ралли
                    Если есть кнопка уменьшения сложности ралли, жмем её
                    '''
                    if iteration == 1:
                        for m in range(15):
                            sn_path = self.__make_snapshot()
                            self.__kg_search_image(sn_path, 'Menu.World.Search.Rally.Decrease.png', vc)
                    else:
                        self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.Rally.Increase.png', vc)

                    time.sleep(1)
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.World.Search.Rally.Search.png', vc)
                    time.sleep(1)

                    vc.touch(270, 460)
                    time.sleep(3)
                    if self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.png', vc):
                        time.sleep(3)
                        self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.Depart.png', vc)
                        time.sleep(1)

                self.__kg_search_image(self.__make_snapshot(), 'Rally.Titan.Send.Rally.Cancel.png', vc)

        self.__kg_open_towers_view()

    def __kg_alliance_challenge(self):
        time.sleep(1)

        vc = self.__get_view_client()

        self.__kg_open_alliance_view()
        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Challenge.png', vc):
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Challenge.Claim.png', vc)
            time.sleep(1)
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Challenge.Claim.png', vc)
            time.sleep(1)

            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Store.Milestones.png', vc):
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Store.Milestones.Claim.png', vc)
                time.sleep(1)
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Store.Milestones.Claim.Confirm.png', vc)
                time.sleep(1)

                # @todo не завершено. Требуется получить фото достижений альянса

            self.__kg_click_back_button()
            time.sleep(1)

        self.__kg_open_towers_view()
        time.sleep(1)

    def __kg_alliance_territory_bonus(self):
        time.sleep(1)

        vc = self.__get_view_client()

        self.__kg_open_alliance_view()
        time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Territory.png', vc):
            time.sleep(1)
            # Если меню еще там, значит доступ в секцию запрещен
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Territory.png'):
                # do nothing
                time.sleep(1)
            else:
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Territory.Claim.png', vc)
                time.sleep(1)
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Territory.Claim.Confirm.png', vc)
                time.sleep(1)

                self.__kg_click_back_button()
                time.sleep(1)

        self.__kg_open_towers_view()
        time.sleep(1)

    def __kg_open_world_view(self):
        vc = self.__get_view_client()
        self.__kg_search_image(self.__make_snapshot(), 'Menu.World.png', vc)
        time.sleep(4)

    def __summon_lava(self):

        # в субботу и воскресенье запускаем отряды на лордов
        currentWeekDay = strftime("%a", gmtime())

        if not (currentWeekDay == 'Thu' or currentWeekDay == 'Fri'):
            logging.info("Current day: " + str(currentWeekDay))
            logging.info("Lava on Thu and Fri only")
            return None

        vc = self.__get_view_client()

        self.__summon_lava_summon()
        self.__kg_open_world_view()

        vc.swipe(random.randint(80, 130), random.randint(300, 490), random.randint(100, 200),
                 random.randint(70, 200))
        time.sleep(1)
        vc.swipe(random.randint(10, 100), random.randint(300, 490), random.randint(100, 200),
                 random.randint(70, 200))

        time.sleep(1)
        vc.swipe(random.randint(10, 100), random.randint(300, 490), random.randint(100, 200),
                 random.randint(70, 200))

        self.__summon_lava_attack()

    def __summon_lava_summon(self):

        vc = self.__get_view_client()

        if self.__open_lava_event_page():
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Lava.Summon.png', vc):
                time.sleep(1)
                # Проверяем. Если остались на этой же странице, то lava недоступна
                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Lava.png'):
                    self.__kg_click_back_button()
                    time.sleep(1)
                else:
                    # оказались на карте
                    time.sleep(5)

                    for n in range(5):
                        vc.swipe(random.randint(70, 200), random.randint(200, 490), random.randint(70, 200),
                                 random.randint(70, 200))
                        time.sleep(2)
                        self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Lava.Summon.Map.Summon.png',
                                               vc)
                        time.sleep(1)
                        if self.__kg_search_image(self.__make_snapshot(),
                                                  'Menu.Regular.Events.Lava.Summon.Map.Summon.png'):
                            # Кнопка еще присутствует, нужно еще сдвинуть карту
                            continue
                        break
            else:
                self.__kg_click_back_button()
                time.sleep(1)

    def __summon_lava_attack(self):

        vc = self.__get_view_client()

        if self.__open_lava_event_page():
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Lava.Go.png', vc):
                time.sleep(3)
                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Lava.Go.Lava.png', vc, True,
                                          [0, 47]):
                    time.sleep(1)
                    if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Lava.Go.Lava.Rally.png', vc):
                        time.sleep(1)
                        self.__kg_search_image(self.__make_snapshot(),
                                               'Menu.Regular.Events.Lava.Go.Lava.Rally.Depart.png', vc)
                        time.sleep(1)
                        self.__kg_open_towers_view()

                else:
                    self.__kg_open_towers_view()
                    time.sleep(1)
                    self.__kg_open_towers_view()

            else:
                self.__kg_click_back_button()
                time.sleep(1)

    def __open_lava_event_page(self):
        vc = self.__get_view_client()

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.png', vc)

        time.sleep(4)

        is_lava_menu_found = False

        for n in range(3):
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Lava.png', vc):
                is_lava_menu_found = True
                break

            vc.swipe(390, 93, 120, 93)
            time.sleep(2)

        if not is_lava_menu_found:
            self.__kg_click_back_button()
            time.sleep(1)

        return is_lava_menu_found

    def __broken_land(self):
        vc = self.__get_view_client()

        if self.__open_broken_land_event_page():
            self.__broken_land_achievements()
            self.__broken_land_quest()
            self.__broken_land_store()

            time.sleep(1)
            self.__kg_click_back_button()

    def __broken_land_store(self):
        vc = self.__get_view_client()
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Quest.png', vc):
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.png', vc):

                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Hammer.png', vc):
                    self.__kg_tunnel_buy_in_store_custom_amount()
                    time.sleep(1)
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Cancel.png', vc)

                time.sleep(1)

                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Potion.png', vc):
                    self.__kg_tunnel_buy_in_store_custom_amount()
                    time.sleep(1)
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Cancel.png', vc)

                time.sleep(1)

                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Dragon.png', vc):
                    self.__kg_tunnel_buy_in_store_custom_amount()
                    time.sleep(1)
                    self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Cancel.png', vc)

            self.__kg_click_back_button()
            time.sleep(1)

    def __broken_land_quest(self):
        vc = self.__get_view_client()
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Quest.png', vc):
            for n in range(9):
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Quest.Claim.png', vc)

            self.__kg_click_back_button()
            time.sleep(1)

    def __broken_land_achievements(self):
        vc = self.__get_view_client()

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Achievements.png', vc):
            for n in range(2):
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Achievements.Claim.png', vc)

            self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Achievements.Alliance.png', vc)
            for n in range(2):
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Achievements.Claim.png', vc)

            self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Achievements.Fraction.png', vc)
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Achievements.Claim.png', vc)

            self.__kg_click_back_button()
            time.sleep(1)

    def __open_broken_land_event_page(self):
        vc = self.__get_view_client()

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.png', vc)
        time.sleep(2)
        is_broken_land_event_active = False

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.png', vc):
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Exit.png'):
                is_broken_land_event_active = True
            else:
                self.__kg_click_back_button()
                time.sleep(1)
        else:
            self.__kg_click_back_button()
            time.sleep(1)

        return is_broken_land_event_active

    def __lava_cave(self):
        vc = self.__get_view_client()

        self.__kg_open_alliance_view()
        time.sleep(2)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.png', vc):
            time.sleep(2)
            # Если ивент открыт, увидим rewards.png
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Rewards.png'):
                self.__lava_cave_rewards()
                self.__lava_cave_play()

                self.__kg_click_back_button()
                time.sleep(1)

                # из-за особенностей гемплея, иногда нужно убрать затемние
                self.__kg_click_back_button()
                time.sleep(1)

        self.__kg_open_towers_view()
        time.sleep(1)

    def __lava_cave_rewards(self):
        vc = self.__get_view_client()

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Rewards.png', vc)
        time.sleep(1)
        self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Rewards.png', vc)
        time.sleep(1)

        for n in range(3):
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Rewards.Claim.png', vc)

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Rewards.Cancel.png', vc)
        time.sleep(1)

    def __lava_cave_play(self):
        vc = self.__get_view_client()

        for n in range(6):
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Play.Stone.White.png', vc,
                                   threshold=.9)

        time.sleep(2)
        for n in range(6):
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Play.Monster2.png', vc):
                time.sleep(1)
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Play.Attack.png', vc)

        time.sleep(2)

        for n in range(6):
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Play.Monster.png', vc):
                time.sleep(1)
                self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Play.Attack.png', vc)

        time.sleep(2)

        for n in range(6):
            time.sleep(1)
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Play.Rock.png', vc)
            self.__kg_search_image(self.__make_snapshot(), 'Menu.Alliance.Lava.Cave.Play.Break.png', vc)

    def __dragon_event_store_buy(self):
        vc = self.__get_view_client()

        if self.__open_dragon_event_page():
            if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.Store.png', vc):
                vc.swipe(200, 300, 200, 500)
                vc.swipe(200, 300, 200, 500)
                time.sleep(3)
                vc.swipe(200, 500, 200, 300)
                time.sleep(2)

                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.Store.Hammer.png', vc):
                    time.sleep(1)
                    if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.Store.Buy.png'):
                        self.__kg_tunnel_buy_in_store_custom_amount()
                        time.sleep(1)
                        self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Cancel.png', vc)

                time.sleep(1)

                if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.Store.Dragon.png', vc):
                    time.sleep(1)
                    if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.Store.Buy.png'):
                        self.__kg_tunnel_buy_in_store_custom_amount()
                        time.sleep(1)
                        self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.BL.Store.Cancel.png', vc)

                self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.Store.Close.png', vc)

            self.__kg_click_back_button()

    def __open_dragon_event_page(self):
        vc = self.__get_view_client()

        self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.png', vc)
        time.sleep(2)
        is_active = False

        # Поиск в меню
        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.png', vc) is None:
            vc.swipe(390, 93, 120, 93)
            time.sleep(1)

        if self.__kg_search_image(self.__make_snapshot(), 'Menu.Regular.Events.Dragon.png', vc):
            is_active = True

        if not is_active:
            self.__kg_click_back_button()
            time.sleep(1)

        return is_active
