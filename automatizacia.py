import os
import time
import logging
import random
import string
import subprocess
from threading import Thread
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from appium.options.android import UiAutomator2Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Настройка логирования в консоль
logging.basicConfig(level=logging.INFO, handlers=[logging.StreamHandler()], format='%(asctime)s - %(message)s')
print = logging.info  # Перенаправление print в консоль

# Пути к папкам и файлам
WORK_DIR = os.path.dirname(os.path.abspath(__file__))
WHATSAPP_SESSION_DIR = os.path.join(WORK_DIR, "whatsapp_sessions")
ERRORS_SCREENSHOT_DIR = os.path.join(WORK_DIR, "errors_screenshots")
PHONE_FILE = os.path.join(WORK_DIR, 'phone_number.txt')
CODE_FILE = os.path.join(WORK_DIR, 'verification_code.txt')  # Изменено на verification_code.txt
INITIAL_SESSION_FILE = os.path.join(WHATSAPP_SESSION_DIR, 'initial_whatsapp_session.ab')
os.makedirs(WHATSAPP_SESSION_DIR, exist_ok=True)
os.makedirs(ERRORS_SCREENSHOT_DIR, exist_ok=True)

# Глобальные переменные
phone_number = None
verification_code = None
driver = None
last_error_time = 0
whatsapp_initialized = False


# Проверка доступности ADB
def check_adb(device_name='emulator-5554'):
    global last_error_time
    try:
        result = subprocess.run(['adb', 'devices'], capture_output=True, text=True, check=True, timeout=5)
        if device_name not in result.stdout:
            print(f"Ошибка: Устройство {device_name} не найдено.")
            if time.time() - last_error_time > 10:
                last_error_time = time.time()
                raise Exception(f"Устройство {device_name} не доступно")
            return False
        print(f"Устройство {device_name} найдено.")
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        print(f"Ошибка проверки ADB: {e}")
        if time.time() - last_error_time > 10:
            last_error_time = time.time()
            raise
        return False


# Ожидание элемента с повторными попытками
def wait_for_element(driver, by, value, timeout=10, retries=2, message="Ожидание элемента"):
    for attempt in range(retries + 1):
        try:
            element = WebDriverWait(driver, timeout).until(EC.presence_of_element_located((by, value)))
            print(f"{message} найден: {by}:{value}")
            return element
        except Exception as e:
            print(f"{message} не найден ({by}:{value}, попытка {attempt + 1}/{retries + 1}): {e}")
            if attempt == retries:
                save_screenshot(f"error_{message.replace(' ', '_')}_{int(time.time())}.png")
                return None
            time.sleep(3)  # Уменьшена задержка до 3 секунд


# Сохранение скриншота ошибки
def save_screenshot(filename):
    if driver:
        screenshot_path = os.path.join(ERRORS_SCREENSHOT_DIR, filename)
        driver.save_screenshot(screenshot_path)
        print(f"Скриншот ошибки сохранён: {screenshot_path}")


# Проверка установки WhatsApp
def check_whatsapp_installation(device_name='emulator-5554'):
    try:
        packages = subprocess.run(['adb', '-s', device_name, 'shell', 'pm', 'list', 'packages'],
                                  capture_output=True, text=True, check=True, timeout=5)
        if 'com.whatsapp' not in packages.stdout:
            print("Ошибка: WhatsApp не установлен.")
            return False
        print("WhatsApp установлен.")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Ошибка проверки установки WhatsApp: {e}")
        save_screenshot(f"error_whatsapp_installation_{int(time.time())}.png")
        return False


# Настройка Appium
def setup_driver(apk_path='C:\\Users\\gspgm\\Downloads\\WhatsApp.apk', device_name='emulator-5554'):
    global driver
    options = UiAutomator2Options()
    options.set_capability('platformName', 'Android')
    options.set_capability('platformVersion', '14')
    options.set_capability('deviceName', device_name)
    options.set_capability('appPackage', 'com.whatsapp')
    options.set_capability('appActivity', '.Main')  # Начальная активность
    options.set_capability('automationName', 'UiAutomator2')
    options.set_capability('noReset', False)
    options.set_capability('app', apk_path)
    options.set_capability('fullReset', False)
    options.set_capability('fastReset', True)
    try:
        driver = webdriver.Remote('http://localhost:4723', options=options)
        print("WhatsApp запущен, ожидание начальных экранов...")
        time.sleep(8)  # Уменьшена задержка до 8 секунд
        return driver
    except Exception as e:
        print(f"Ошибка инициализации Appium: {e}")
        save_screenshot(f"error_appium_init_{int(time.time())}.png")
        if driver:
            driver.quit()
        return None


# Очистка данных WhatsApp для возврата к начальному экрану
def clear_whatsapp_data(device_name='emulator-5554'):
    try:
        subprocess.run(['adb', '-s', device_name, 'shell', 'pm', 'clear', 'com.whatsapp'], check=True, timeout=5)
        print("Данные WhatsApp очищены, возвращён к экрану ввода номера.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    except subprocess.CalledProcessError as e:
        print(f"Ошибка очистки данных WhatsApp: {e}")
        save_screenshot(f"error_clear_whatsapp_data_{int(time.time())}.png")


# Обработка окна Custom ROM
def handle_custom_rom_dialog(driver):
    if not driver:
        print("Ошибка: Драйвер не инициализирован.")
        save_screenshot(f"error_driver_not_initialized_{int(time.time())}.png")
        return False
    custom_rom_ok_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[contains(@text, "OK")]',
                                            timeout=15, message="Окно Custom ROM")
    if custom_rom_ok_button:
        custom_rom_ok_button.click()
        print("Нажата кнопка 'OK' в окне Custom ROM.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
        return True
    else:
        print("Предупреждение: Окно Custom ROM не найдено, продолжаем.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
        return False


# Согласие с EULA и обработка разрешений
def accept_eula(driver):
    agree_button = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/eula_accept', timeout=15,
                                    message="Кнопка согласия с EULA")
    if agree_button:
        agree_button.click()
        print("Согласие с условиями принято.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
        handle_permissions(driver)  # Обработка кнопки Allow после EULA
        return True
    else:
        print("Ошибка: Кнопка согласия с EULA не найдена.")
        save_screenshot(f"error_eula_accept_{int(time.time())}.png")
        return False


# Выбор страны Russia
def select_country_russia(driver):
    country_field = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/registration_country', timeout=8,
                                     message="Поле выбора страны")
    if country_field:
        country_field.click()
        print("Открыто меню выбора страны.")
        time.sleep(2)  # Уменьшена задержка до 2 секунд
        size = driver.get_window_size()
        start_x = int(size['width'] * 0.9)  # Центр по ширине
        start_y = int(size['height'] * 0.9)  # 90% от высоты (начало свайпа)
        end_y = int(size['height'] * 0.73)  # 73% от высоты (конец свайпа)

        for _ in range(3):
            # Выполняем свайп от start_y к end_y с увеличенной скоростью
            driver.swipe(start_x, start_y, start_x, end_y, 200)  # Уменьшена задержка до 200 мс
            print(f"Произведён свайп от ({start_x}, {start_y}) до ({start_x}, {end_y}).")
            time.sleep(2)  # Уменьшена задержка до 2 секунд
            country_option = wait_for_element(driver, AppiumBy.XPATH, "//*[@text='Russia']", timeout=8,
                                              message="Страна Russia")
            if country_option:
                country_option.click()
                print("Страна Russia выбрана.")
                time.sleep(2)  # Уменьшена задержка до 2 секунд
                return True
        print("Ошибка: Страна 'Russia' не найдена после трёх попыток.")
        save_screenshot(f"error_country_russia_{int(time.time())}.png")
        return False
    else:
        print("Ошибка: Поле страны не найдено.")
        save_screenshot(f"error_country_field_{int(time.time())}.png")
        return False


# Обработка разрешений
def handle_permissions(driver):
    original_context = driver.current_context
    contexts = driver.contexts
    print(f"Доступные контексты: {contexts}")

    try:
        # Переключение на системный контекст (например, NATIVE_APP)
        if 'NATIVE_APP' in contexts:
            driver.switch_to.context('NATIVE_APP')
            print("Переключено на системный контекст NATIVE_APP.")
        else:
            print("Контекст NATIVE_APP не найден, остаёмся в текущем контексте.")

        for attempt in range(4):  # Увеличено до 4 попыток
            print(f"Попытка {attempt + 1}/4 найти кнопку 'Allow' в системном диалоге...")
            # Проверка системного диалога разрешений для Android 14
            allow_button_system = wait_for_element(driver, AppiumBy.ID,
                                                   'com.android.permissioncontroller:id/permission_allow_button',
                                                   timeout=20, message="Кнопка Allow (системный диалог)")
            if allow_button_system:
                allow_button_system.click()
                print("Нажата кнопка 'Allow' в системном диалоге разрешений.")
                time.sleep(3)  # Уменьшена задержка до 3 секунд
                return True

            # Альтернативный XPATH для кнопки Allow
            allow_button_xpath = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="ALLOW"]',
                                                  timeout=20, message="Кнопка разрешений")
            if allow_button_xpath:
                allow_button_xpath.click()
                print("Нажата кнопка 'Allow' в приложении.")
                time.sleep(3)  # Уменьшена задержка до 3 секунд
                return True

            # Клик по координатам (адаптировано для системного диалога)
            size = driver.get_window_size()
            allow_x, allow_y = int(size['width'] * 0.75), int(size['height'] * 0.85)  # 75% ширины, 85% высоты
            driver.tap([(allow_x, allow_y)])
            print(f"Клик по координатам ({allow_x}, {allow_y}) для кнопки 'Allow'.")
            time.sleep(3)  # Уменьшена задержка до 3 секунд
            # Проверка успешности клика (простая задержка)
            continue

        print("Кнопка 'Allow' не найдена после всех попыток, продолжаем без обработки разрешений.")
        return True  # Изменено: продолжаем даже если не найдено

    finally:
        # Возвращение к исходному контексту
        driver.switch_to.context(original_context)
        print(f"Возвращено в исходный контекст: {original_context}")


# Обработка дополнительных диалоговых окон
def handle_additional_dialogs(driver):
    print("Проверка дополнительных диалоговых окон...")
    for _ in range(3):  # Максимум 3 попытки
        allow_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="ALLOW"]', timeout=10,
                                        message="Кнопка ALLOW")
        deny_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="DENY"]', timeout=10,
                                       message="Кнопка DENY")
        ok_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="OK"]', timeout=10,
                                     message="Кнопка OK")
        cancel_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="CANCEL"]', timeout=10,
                                         message="Кнопка CANCEL")

        if allow_button:
            allow_button.click()
            print("Нажата кнопка 'ALLOW'.")
            time.sleep(3)  # Уменьшена задержка до 3 секунд
        elif deny_button:
            deny_button.click()
            print("Нажата кнопка 'DENY'.")
            time.sleep(3)  # Уменьшена задержка до 3 секунд
        elif ok_button:
            ok_button.click()
            print("Нажата кнопка 'OK'.")
            time.sleep(3)  # Уменьшена задержка до 3 секунд
        elif cancel_button:
            cancel_button.click()
            print("Нажата кнопка 'CANCEL'.")
            time.sleep(3)  # Уменьшена задержка до 3 секунд
        else:
            print("Дополнительные диалоговые окна не найдены, продолжаем.")
            break
        time.sleep(3)  # Уменьшена задержка между проверками до 3 секунд


# Форматирование номера
def format_phone_number(phone_number):
    if phone_number:
        # Удаляем все нецифровые символы
        number = ''.join(filter(str.isdigit, phone_number))
        if len(number) >= 10:
            # Для России берём последние 10 цифр
            number = number[-10:]
        if len(number) == 10:
            return number
        print(f"Ошибка: Номер {phone_number} не соответствует формату (ожидается 10 цифр).")
        return None
    return phone_number


# Ввод номера с использованием ADB для ввода текста напрямую
def enter_phone_number(driver, phone_number):
    print(f"Начало ввода номера: {phone_number}")
    formatted_number = format_phone_number(phone_number)
    if not formatted_number:
        print("Ошибка: Неверный формат номера.")
        return False
    print(f"Форматированный номер (без +7): {formatted_number}")

    phone_input = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/registration_phone', timeout=30,
                                   message="Поле ввода номера")
    if phone_input:
        save_screenshot(f"before_phone_input_{int(time.time())}.png")
        phone_input.click()
        time.sleep(2)  # Даём время на фокус и открытие клавиатуры
        save_screenshot(f"after_phone_input_click_{int(time.time())}.png")
        phone_input.clear()
        time.sleep(2)  # Даём время на очистку

        # Используем ADB для ввода номера напрямую
        try:
            subprocess.run(['adb', 'shell', 'input', 'text', formatted_number], check=True)
            print(f"Номер введён через ADB: {formatted_number}")
            time.sleep(2)
        except Exception as e:
            print(f"Ошибка ввода через ADB: {e}")
            save_screenshot(f"error_adb_input_{int(time.time())}.png")
            return False

        # Проверка введённого текста с учётом возможной маски (удаляем все нецифровые символы)
        time.sleep(2)
        actual_text = phone_input.get_attribute('text').replace('-', '').replace(' ', '')  # Удаляем дефисы и пробелы
        if actual_text == formatted_number:
            print("Номер успешно вставлен в поле WhatsApp.")
        else:
            print(f"Ошибка: Введённый номер ({actual_text}) не соответствует ожидаемому ({formatted_number}).")
            # Попытка исправления: очистка и повторный ввод
            phone_input.clear()
            time.sleep(1)
            subprocess.run(['adb', 'shell', 'input', 'text', formatted_number], check=True)
            time.sleep(2)
            actual_text = phone_input.get_attribute('text').replace('-', '').replace(' ', '')
            if actual_text == formatted_number:
                print("Номер успешно вставлен после повторной попытки.")
            else:
                save_screenshot(f"error_phone_input_mismatch_{int(time.time())}.png")
                return False
        save_screenshot(f"after_phone_input_{int(time.time())}.png")

        # Нажатие кнопки Next
        next_button = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/registration_submit', timeout=30,
                                       message="Кнопка Далее")
        if next_button:
            next_button.click()
            print("Нажата кнопка 'Next'.")
        else:
            next_button_alt = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/next', timeout=30,
                                               message="Альтернативная кнопка Далее")
            if next_button_alt:
                next_button_alt.click()
                print("Нажата альтернативная кнопка 'Next'.")
            else:
                next_button_xpath = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="Next"]',
                                                     timeout=30, message="Кнопка Next (XPath)")
                if next_button_xpath:
                    next_button_xpath.click()
                    print("Нажата кнопка 'Next' через XPath.")
                else:
                    print("Ошибка: Кнопка 'Next' не найдена ни одним способом.")
                    save_screenshot(f"error_next_button_{int(time.time())}.png")
                    return False
        time.sleep(3)

        # Нажатие кнопки Yes (подтверждение номера)
        yes_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="Yes"]', timeout=30,
                                      message="Кнопка Yes")
        if yes_button:
            yes_button.click()
            print("Нажата кнопка 'Yes' для подтверждения номера.")
            time.sleep(3)
        else:
            print("Предупреждение: Кнопка 'Yes' не найдена, возможно, не требуется.")
            time.sleep(3)
    else:
        print("Ошибка: Поле номера не найдено.")
        save_screenshot(f"error_phone_input_{int(time.time())}.png")
        return False
    return True


# Форматирование кода верификации (удаляем нецифровые символы, если есть)
def format_verification_code(code):
    if code:
        return ''.join(filter(str.isdigit, code))
    return code


# Ввод кода верификации с использованием ADB для надежного ввода
def enter_verification_code(driver, verification_code):
    if not verification_code:
        print("Ошибка: Код верификации не указан.")
        save_screenshot(f"error_no_verification_code_{int(time.time())}.png")
        return False

    formatted_code = format_verification_code(verification_code)
    if len(formatted_code) != 6:
        print(f"Ошибка: Код {formatted_code} не соответствует формату (ожидается 6 цифр).")
        return False
    print(f"Форматированный код: {formatted_code}")

    code_input = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/verify_sms_code_input', timeout=15,
                                  message="Поле ввода кода")
    if code_input:
        save_screenshot(f"before_code_input_{int(time.time())}.png")
        code_input.click()
        time.sleep(2)  # Даём время на фокус
        code_input.clear()
        time.sleep(2)  # Даём время на очистку

        # Используем ADB для ввода кода напрямую
        try:
            subprocess.run(['adb', 'shell', 'input', 'text', formatted_code], check=True)
            print(f"Код введён через ADB: {formatted_code}")
            time.sleep(2)
        except Exception as e:
            print(f"Ошибка ввода кода через ADB: {e}")
            save_screenshot(f"error_adb_code_input_{int(time.time())}.png")
            return False

        # Проверка введённого текста (удаляем дефисы для сравнения)
        time.sleep(2)
        actual_text = code_input.get_attribute('text').replace('-', '')
        if actual_text == formatted_code:
            print("Код успешно вставлен в поле WhatsApp.")
        else:
            print(f"Ошибка: Введённый код ({actual_text}) не соответствует ожидаемому ({formatted_code}).")
            # Попытка исправления: очистка и повторный ввод
            code_input.clear()
            time.sleep(1)
            subprocess.run(['adb', 'shell', 'input', 'text', formatted_code], check=True)
            time.sleep(2)
            actual_text = code_input.get_attribute('text').replace('-', '')
            if actual_text == formatted_code:
                print("Код успешно вставлен после повторной попытки.")
            else:
                save_screenshot(f"error_code_input_mismatch_{int(time.time())}.png")
                return False
        save_screenshot(f"after_code_input_{int(time.time())}.png")
        time.sleep(3)  # Даём время на авто-верификацию
    else:
        print("Ошибка: Поле кода не найдено.")
        save_screenshot(f"error_code_input_{int(time.time())}.png")
        return False

    not_now_button_contacts = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="NOT NOW"]',
                                               timeout=15, message="Кнопка Not Now")
    if not_now_button_contacts:
        not_now_button_contacts.click()
        print("Нажата кнопка 'Not Now' для контактов.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    else:
        print("Предупреждение: Меню 'Contacts and Media' не найдено, пропускаем.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд

    cancel_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.Button[@text="CANCEL"]', timeout=15,
                                     message="Кнопка Cancel")
    if cancel_button:
        cancel_button.click()
        print("Нажата кнопка 'Cancel' для восстановления.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    else:
        print("Предупреждение: Меню 'Restore a backup' не найдено, пропускаем.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд

    handle_additional_dialogs(driver)  # Обработка дополнительных меню
    return True


# Установка никнейма
def set_random_nickname(driver):
    menu_button = wait_for_element(driver, AppiumBy.ACCESSIBILITY_ID, 'Menu', timeout=15, message="Кнопка меню")
    if not menu_button:
        print("Ошибка: Меню не найдено.")
        save_screenshot(f"error_menu_button_{int(time.time())}.png")
        return False
    menu_button.click()
    time.sleep(3)  # Уменьшена задержка до 3 секунд

    settings_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.TextView[@text="Settings"]',
                                       timeout=15, message="Кнопка Settings")
    if not settings_button:
        print("Ошибка: Настройки не найдены.")
        save_screenshot(f"error_settings_button_{int(time.time())}.png")
        return False
    settings_button.click()
    time.sleep(3)  # Уменьшена задержка до 3 секунд

    profile_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.TextView[@text="Your name"]',
                                      timeout=15, message="Кнопка Your name")
    if not profile_button:
        print("Ошибка: Кнопка 'Your name' не найдена.")
        save_screenshot(f"error_profile_button_{int(time.time())}.png")
        return False
    profile_button.click()
    time.sleep(3)  # Уменьшена задержка до 3 секунд

    nickname_field = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/name', timeout=15, message="Поле никнейма")
    if nickname_field:
        random_nickname = ''.join(random.choices(string.ascii_letters, k=8))
        nickname_field.clear()
        nickname_field.send_keys(random_nickname)
        print(f"Установлен никнейm: {random_nickname}")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
        next_button = wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/next', timeout=15, message="Кнопка Next")
        if next_button:
            next_button.click()
            time.sleep(3)  # Уменьшена задержка до 3 секунд
        else:
            print("Ошибка: Кнопка 'Next' не найдена.")
            save_screenshot(f"error_next_button_nickname_{int(time.time())}.png")
            return False
    else:
        print("Ошибка: Поле никнейма не найдено.")
        save_screenshot(f"error_nickname_field_{int(time.time())}.png")
        return False
    return True


# Разлогин с возврата к начальному экрану
def logout_linked_devices(driver):
    menu_button = wait_for_element(driver, AppiumBy.ACCESSIBILITY_ID, 'Menu', timeout=15, message="Кнопка меню")
    if menu_button:
        menu_button.click()
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    else:
        print("Ошибка: Меню не найдено.")
        save_screenshot(f"error_logout_menu_{int(time.time())}.png")
        return False

    settings_button = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.TextView[@text="Settings"]',
                                       timeout=15, message="Кнопка Settings")
    if settings_button:
        settings_button.click()
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    else:
        print("Ошибка: Настройки не найдены.")
        save_screenshot(f"error_logout_settings_{int(time.time())}.png")
        return False

    linked_devices = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.TextView[@text="Linked devices"]',
                                      timeout=15, message="Кнопка Linked devices")
    if linked_devices:
        linked_devices.click()
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    else:
        print("Ошибка: Linked devices не найдены.")
        save_screenshot(f"error_linked_devices_{int(time.time())}.png")
        return False

    logout_all = wait_for_element(driver, AppiumBy.XPATH, '//android.widget.TextView[@text="Log out from all devices"]',
                                  timeout=15, message="Кнопка Log out")
    if logout_all:
        logout_all.click()
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    else:
        print("Ошибка: Log out from all devices не найдена.")
        save_screenshot(f"error_logout_all_{int(time.time())}.png")
        return False

    confirm = wait_for_element(driver, AppiumBy.ID, 'android:id/button1', timeout=15, message="Кнопка подтверждения")
    if confirm:
        confirm.click()
        print("Разлогин завершен.")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
    else:
        print("Ошибка: Кнопка подтверждения не найдена.")
        save_screenshot(f"error_logout_confirm_{int(time.time())}.png")
        return False
    return True


# Сохранение сессии WhatsApp
def save_whatsapp_session(device_name='emulator-5554'):
    session_file = os.path.join(WHATSAPP_SESSION_DIR, f'whatsapp_session_{phone_number}.ab')
    os.makedirs(WHATSAPP_SESSION_DIR, exist_ok=True)
    try:
        subprocess.run(['adb', '-s', device_name, 'backup', '-f', session_file, 'com.whatsapp'], check=True,
                       input=b'\n', text=True, timeout=5)
        print(f"Сессия WhatsApp сохранена в: {session_file}")
        time.sleep(3)  # Уменьшена задержка до 3 секунд
        return session_file
    except subprocess.CalledProcessError as e:
        print(f"Ошибка при сохранении сессии WhatsApp: {e}")
        save_screenshot(f"error_session_save_{int(time.time())}.png")
        return None


# Чтение данных из файлов
def read_data():
    global phone_number, verification_code
    try:
        if os.path.exists(PHONE_FILE):
            with open(PHONE_FILE, 'r') as f:
                phone_number = f.read().strip()
            print(f"Прочитан номер телефона: {phone_number}")
            os.remove(PHONE_FILE)  # Удаляем файл после чтения
        if os.path.exists(CODE_FILE):
            with open(CODE_FILE, 'r') as f:
                # Читаем первую строку как код, предполагая, что файл может содержать несколько кодов
                verification_code = f.readline().strip()
            print(f"Прочитан код верификации: {verification_code}")
            os.remove(CODE_FILE)  # Удаляем файл после чтения
    except Exception as e:
        print(f"Ошибка при чтении данных из файлов: {e}")
        save_screenshot(f"error_read_data_{int(time.time())}.png")


# Инициализация WhatsApp до экрана ввода номера
def initialize_whatsapp():
    global driver, whatsapp_initialized
    if not check_adb():
        return
    try:
        driver = setup_driver()
        if driver:
            if not handle_custom_rom_dialog(driver):
                raise Exception("Не удалось обработать окно Custom ROM.")
            if not accept_eula(driver):
                raise Exception("Не удалось принять EULA.")
            if not select_country_russia(driver):
                raise Exception("Не удалось выбрать страну Russia.")
            whatsapp_initialized = True
            print("WhatsApp инициализирован, ожидание номера телефона...")
    except Exception as e:
        print(f"Ошибка при инициализации WhatsApp: {e}")
        save_screenshot(f"error_whatsapp_init_{int(time.time())}.png")
        if driver:
            driver.quit()
            driver = None
        time.sleep(3)  # Уменьшена задержка до 3 секунд


# Автоматизация WhatsApp
def start_automation():
    global driver, phone_number
    if not phone_number or not driver:
        return
    if not check_adb():
        return
    try:
        if enter_phone_number(driver, phone_number):
            print("Номер введен, ожидание кода...")
            # Проверка активности WhatsApp после ввода номера
            time.sleep(6)  # Увеличена задержка для стабилизации
            if not wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/verify_sms_code_input', timeout=10, retries=2,
                                    message="Поле ввода кода после номера"):
                print("WhatsApp вылетел после ввода номера, перезапуск процесса...")
                if driver:
                    driver.quit()
                driver = None
                initialize_whatsapp()
        else:
            raise Exception("Ошибка ввода номера.")
    except Exception as e:
        print(f"Ошибка при запуске автоматизации: {e}")
        save_screenshot(f"error_start_automation_{int(time.time())}.png")
        if driver:
            driver.quit()
            driver = None
        time.sleep(3)  # Уменьшена задержка до 3 секунд


def complete_automation():
    global driver, phone_number, verification_code
    if not driver or not verification_code:
        print("Ошибка: Нет драйвера или кода для завершения автоматизации.")
        save_screenshot(f"error_complete_automation_{int(time.time())}.png")
        return
    if not check_adb():
        return
    try:
        if enter_verification_code(driver, verification_code):
            pass
        else:
            raise Exception("Ошибка ввода кода верификации.")
        if not set_random_nickname(driver):
            raise Exception("Ошибка установки никнейма.")
        session_file = save_whatsapp_session()
        if session_file:
            print(
                f"✅ Аккаунт создан ✅:\n"
                f"Номер: {phone_number}\n"
                f"Сессия: {session_file}"
            )
        if not logout_linked_devices(driver):
            raise Exception("Ошибка разлогина.")
        driver.quit()
        time.sleep(3)  # Уменьшена задержка до 3 секунд
        clear_whatsapp_data()
        driver = None
    except Exception as e:
        print(f"Ошибка при завершении автоматизации: {e}")
        save_screenshot(f"error_complete_automation_final_{int(time.time())}.png")
    finally:
        if driver:
            driver.quit()
            print("Сессия Appium закрыта.")
            time.sleep(3)  # Уменьшена задержка до 3 секунд
            driver = None
        phone_number = None
        verification_code = None
        time.sleep(3)  # Уменьшена задержка до 3 секунд


# Проверка состояния WhatsApp
def check_whatsapp_state():
    global driver, whatsapp_initialized
    while whatsapp_initialized:
        if not driver or not check_adb():
            print("Эмулятор или WhatsApp недоступен, перезапуск процесса...")
            if driver:
                driver.quit()
            driver = None
            initialize_whatsapp()
        else:
            # Проверка активности WhatsApp (например, наличие поля ввода кода или номера)
            if not wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/registration_phone', timeout=5, retries=1,
                                    message="Поле ввода номера") and \
                    not wait_for_element(driver, AppiumBy.ID, 'com.whatsapp:id/verify_sms_code_input', timeout=5,
                                         retries=1, message="Поле ввода кода"):
                print("WhatsApp не в активном состоянии, перезапуск процесса...")
                if driver:
                    driver.quit()
                driver = None
                initialize_whatsapp()
        time.sleep(15)  # Проверка каждые 15 секунд


# Запуск автоматизации
def start_auto():
    if not check_adb() or not check_whatsapp_installation():
        print("Ошибка: Проверка устройств или WhatsApp не пройдена. Перезапуск через 10 секунд...")
        time.sleep(10)
        return start_auto()

    def check_and_process():
        global driver
        if not driver:
            initialize_whatsapp()
        # Запуск проверки состояния WhatsApp
        whatsapp_thread = Thread(target=check_whatsapp_state)
        whatsapp_thread.daemon = True
        whatsapp_thread.start()

        while True:
            read_data()
            if phone_number and not verification_code and driver:
                start_automation()
            if verification_code and driver:
                complete_automation()
            time.sleep(3)  # Уменьшена задержка до 3 секунд

    auto_thread = Thread(target=check_and_process)
    auto_thread.daemon = True
    auto_thread.start()

    try:
        while True:
            time.sleep(3)  # Уменьшена задержка до 3 секунд
    except KeyboardInterrupt:
        print("Скрипт прерван пользователем. Завершение...")
        if driver:
            driver.quit()
            time.sleep(3)  # Уменьшена задержка до 3 секунд


if __name__ == "__main__":
    start_auto()