import socket
import threading
import json
import os
import ctypes
import base64
import platform

HOST = '0.0.0.0'
PORT = 12345
DATA_FILE = 'chat_data.json'
UPLOAD_DIR = 'uploads'

os.makedirs(UPLOAD_DIR, exist_ok=True)

# Определяем расширение библиотеки
SYSTEM = platform.system().lower()
if SYSTEM == "windows":
    LIB_EXT = ".dll"
elif SYSTEM == "darwin":
    LIB_EXT = ".dylib"
else:
    LIB_EXT = ".so"

# Глобальные переменные
clients = {}
nick_to_socket = {}
offline_messages = {}
blacklists = {}
last_ip_to_nick = {}
global_filter_path = None  # ЕДИНСТВЕННЫЙ ГЛОБАЛЬНЫЙ ФИЛЬТР

def load_data():
    global offline_messages, blacklists, last_ip_to_nick
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                offline_messages = {k: v for k, v in data.get('offline_messages', {}).items()}
                blacklists = {k: set(v) for k, v in data.get('blacklists', {}).items()}
                last_ip_to_nick = {
                    ip: nick for ip, nick in data.get('last_ip_to_nick', {}).items()
                    if nick and isinstance(nick, str) and not nick.startswith(('#', '@'))
                }
        except Exception as e:
            print(f"⚠️ Ошибка загрузки данных: {e}")

def save_data():
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump({
            'offline_messages': offline_messages,
            'blacklists': {k: list(v) for k, v in blacklists.items()},
            'last_ip_to_nick': last_ip_to_nick
        }, f, ensure_ascii=False, indent=2)

load_data()

def broadcast(message, exclude=None):
    for client in clients:
        if client != exclude:
            try:
                client.send((message + "\n").encode('utf-8'))
            except:
                pass

def is_message_banned(message):
    """Глобальная проверка сообщения через DLL"""
    if not global_filter_path or not os.path.exists(global_filter_path):
        return False
    try:
        lib = ctypes.CDLL(global_filter_path)
        func = lib.contains_banned_word
        func.argtypes = [ctypes.c_char_p]
        func.restype = ctypes.c_int
        return bool(func(message.encode('utf-8')))
    except Exception as e:
        print(f"[FILTER ERROR]: {e}")
        return False

def send_to_nick(sender_nick, target_nick, message_text):
    if is_message_banned(message_text):
        sender_sock = nick_to_socket.get(sender_nick)
        if sender_sock:
            sender_sock.send("❌ Личное сообщение заблокировано глобальным фильтром.\n".encode('utf-8'))
        return

    if target_nick not in nick_to_socket:
        if target_nick not in offline_messages:
            offline_messages[target_nick] = []
        if len(offline_messages[target_nick]) >= 10:
            sender_sock = nick_to_socket.get(sender_nick)
            if sender_sock:
                sender_sock.send("❌ Ящик пользователя переполнен.\n".encode('utf-8'))
            return
        offline_messages[target_nick].append(f"[Оффлайн] От {sender_nick}: {message_text}")
        sender_sock = nick_to_socket.get(sender_nick)
        if sender_sock:
            sender_sock.send(f"📨 Сообщение сохранено для {target_nick}.\n".encode('utf-8'))
        save_data()
        return

    target_sock = nick_to_socket[target_nick]
    sender_info = clients.get(nick_to_socket.get(sender_nick, None), {})
    is_fav = sender_info.get('fav') == target_nick

    if is_fav:
        formatted = f"\033[92m[ЛИЧНО от ★{sender_nick}★] {message_text}\033[0m"
    else:
        formatted = f"\033[93m[ЛИЧНО от {sender_nick}] {message_text}\033[0m"

    try:
        target_sock.send((formatted + "\n").encode('utf-8'))
    except:
        pass

def send_welcome_guide(client_socket):
    guide = f"""
┌──────────────────────────────────────────────────────────────────────────────┐
│                        🌟 ДОБРО ПОЖАЛОВАТЬ В ЧАТ!                           │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│ 🔒 ГЛОБАЛЬНЫЙ ФИЛЬТР                                                         │
│    Любой пользователь может загрузить фильтр для ВСЕГО чата:                  │
│      /upload_filter filter{LIB_EXT}                                          │
│                                                                              │
│    После загрузки ВСЕ сообщения (общие и личные) проверяются этим фильтром.   │
│                                                                              │
│    Формат библиотеки:                                                        │
│      extern "C" int contains_banned_word(const char* message);               │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
"""
    client_socket.send((guide + "\n").encode('utf-8'))

def handle_command(client_sock, nick, cmd):
    global global_filter_path
    parts = cmd.split(' ', 1)
    command = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""

    if command == '#help':
        help_text = f"""
Доступные команды:
#help                 — этот список
/upload_filter filter{LIB_EXT} — загрузить ГЛОБАЛЬНЫЙ фильтр
#list                 — онлайн-пользователи
#offline              — пользователи с отложенными сообщениями
#ban ник              — чёрный список
#unban ник            — убрать из чёрного списка
#fav ник              — любимый писатель
#unfav                — сбросить
"""
        client_sock.send((help_text + "\n").encode('utf-8'))

    elif command == '/upload_filter':
        if not args.endswith(LIB_EXT):
            client_sock.send(f"❌ Ожидаются файлы с расширением {LIB_EXT}\n".encode('utf-8'))
            return

        client_sock.send("Ожидаю base64-данные библиотеки:\n".encode('utf-8'))
        b64_data = client_sock.recv(1024*1024).decode('utf-8').strip()
        try:
            binary = base64.b64decode(b64_data)
            safe_name = "".join(c for c in args if c.isalnum() or c in "._-")
            filepath = os.path.join(UPLOAD_DIR, f"global_{safe_name}")
            with open(filepath, 'wb') as f:
                f.write(binary)
            global_filter_path = filepath
            broadcast(f"🛡️ Глобальный фильтр активирован пользователем {nick}!")
            client_sock.send(f"✅ Глобальный фильтр загружен: {safe_name}\n".encode('utf-8'))
        except Exception as e:
            client_sock.send(f"❌ Ошибка загрузки: {e}\n".encode('utf-8'))

    elif command == '#list':
        online = ', '.join(nick_to_socket.keys()) if nick_to_socket else "никого"
        client_sock.send(f"Онлайн: {online}\n".encode('utf-8'))

    elif command == '#offline':
        offline_users = ', '.join(offline_messages.keys()) if offline_messages else "нет"
        client_sock.send(f"Пользователи с отложенными сообщениями: {offline_users}\n".encode('utf-8'))

    elif command == '#ban':
        target = args.strip()
        if not target or target == nick or (target not in nick_to_socket and target not in offline_messages):
            client_sock.send("❌ Некорректный ник.\n".encode('utf-8'))
            return
        if nick not in blacklists:
            blacklists[nick] = set()
        blacklists[nick].add(target)
        save_data()
        client_sock.send(f"✅ {target} добавлен в ваш чёрный список.\n".encode('utf-8'))

    elif command == '#unban':
        target = args.strip()
        if nick in blacklists and target in blacklists[nick]:
            blacklists[nick].remove(target)
            save_data()
            client_sock.send(f"✅ {target} удалён из чёрного списка.\n".encode('utf-8'))
        else:
            client_sock.send("❌ Пользователь не в вашем чёрном списке.\n".encode('utf-8'))

    elif command == '#fav':
        target = args.strip()
        if target and (target in nick_to_socket or target in offline_messages):
            clients[client_sock]['fav'] = target
            client_sock.send(f"✅ Теперь сообщения от {target} подсвечиваются.\n".encode('utf-8'))
        else:
            client_sock.send("❌ Пользователь не найден.\n".encode('utf-8'))

    elif command == '#unfav':
        clients[client_sock]['fav'] = None
        client_sock.send("✅ Любимый писатель сброшен.\n".encode('utf-8'))

    else:
        client_sock.send("❌ Неизвестная команда. Введите #help.\n".encode('utf-8'))

def handle_client(client_socket, client_ip):
    global clients, nick_to_socket

    suggested_nick = last_ip_to_nick.get(client_ip)
    if suggested_nick and 1 <= len(suggested_nick) <= 20 and not suggested_nick.startswith(('#', '@')):
        client_socket.send(f"Авто-ник по IP: {suggested_nick}. Нажмите Enter или введите новый ник: \n".encode('utf-8'))
        resp = client_socket.recv(1024).decode('utf-8').strip()
        candidate = suggested_nick if resp == "" else resp
    else:
        client_socket.send("Введите ваш ник (без # и @, до 20 символов): \n".encode('utf-8'))
        candidate = client_socket.recv(1024).decode('utf-8').strip()

    if not candidate or candidate.startswith(('#', '@')) or not (1 <= len(candidate) <= 20):
        candidate = f"Guest_{len(clients) + 1}"

    nickname = candidate
    original = nickname
    counter = 1
    while nickname in nick_to_socket:
        nickname = f"{original}_{counter}"
        counter += 1

    clients[client_socket] = {'nick': nickname, 'ip': client_ip, 'fav': None}
    nick_to_socket[nickname] = client_socket
    last_ip_to_nick[client_ip] = nickname
    save_data()

    broadcast(f"✅ {nickname} присоединился к чату.")
    send_welcome_guide(client_socket)

    if nickname in offline_messages:
        for msg in offline_messages[nickname]:
            client_socket.send(f"\033[96m📬 {msg}\033[0m\n".encode('utf-8'))
        del offline_messages[nickname]
        save_data()

    try:
        while True:
            raw = client_socket.recv(1024).decode('utf-8')
            if not raw or raw.strip().lower() == '/exit':
                break

            msg = raw.strip()
            if not msg:
                continue

            if msg.startswith(('#', '/')):
                handle_command(client_socket, nickname, msg)
            elif msg.startswith('@'):
                parts = msg.split(' ', 1)
                if len(parts) < 2:
                    client_socket.send("❌ Использование: @ник сообщение\n".encode('utf-8'))
                    continue
                target = parts[0][1:]
                text = parts[1]

                if nickname in blacklists.get(target, set()):
                    client_socket.send(f"❌ {target} занёс вас в чёрный список.\n".encode('utf-8'))
                    continue

                send_to_nick(nickname, target, text)
            else:
                if is_message_banned(msg):
                    client_socket.send("❌ Сообщение заблокировано глобальным фильтром.\n".encode('utf-8'))
                else:
                    fav_of_others = [n for n, info in clients.items() if info.get('fav') == nickname]
                    formatted = f"\033[92m★{nickname}★: {msg}\033[0m" if fav_of_others else f"{nickname}: {msg}"
                    broadcast(formatted, exclude=client_socket)

    except Exception as e:
        print(f"Ошибка у {nickname}: {e}")
    finally:
        if nickname:
            clients.pop(client_socket, None)
            nick_to_socket.pop(nickname, None)
            broadcast(f"❌ {nickname} покинул чат.")
        client_socket.close()

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(10)
    print(f"🚀 Сервер запущен на {HOST}:{PORT} (ОС: {SYSTEM})")
    print(f"Ожидается фильтр с расширением: {LIB_EXT}\n")

    while True:
        client_socket, addr = server.accept()
        client_ip = addr[0]
        thread = threading.Thread(target=handle_client, args=(client_socket, client_ip))
        thread.daemon = True
        thread.start()

if __name__ == "__main__":
    start_server()