import socket
import threading
import sys
import base64
import os

HOST = '127.0.0.1'
PORT = 12345

def receive_messages(client_socket):
    buffer = ""
    while True:
        try:
            data = client_socket.recv(4096)
            if not data:
                break
            buffer += data.decode('utf-8', errors='ignore')
        except OSError:
            break

        while '\n' in buffer:
            line, buffer = buffer.split('\n', 1)
            sys.stdout.write('\r\033[K')
            sys.stdout.write(line + '\n')
            sys.stdout.flush()

    print("\n⚠️  Соединение закрыто.")

def main():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client.connect((HOST, PORT))
    except ConnectionRefusedError:
        print("❌ Сервер не запущен.")
        return

    prompt = b""
    while b"\n" not in prompt:
        prompt += client.recv(1)
    prompt = prompt.decode('utf-8', errors='ignore')
    print(prompt, end='', flush=True)

    nickname = input()
    client.send((nickname + "\n").encode('utf-8'))

    thread = threading.Thread(target=receive_messages, args=(client,))
    thread.daemon = True
    thread.start()

    print(f"\n💡 Загрузите глобальный фильтр:")
    print(f"   /upload_filter filter{'.dll' if os.name == 'nt' else '.so'}\n")

    try:
        while True:
            msg = input()
            if msg.strip().lower() == '/exit':
                break

            if msg.startswith('/upload_filter '):
                filename = msg.split(' ', 1)[1]
                if os.path.isfile(filename):
                    with open(filename, 'rb') as f:
                        b64_data = base64.b64encode(f.read()).decode('utf-8')
                    client.send((msg + "\n").encode('utf-8'))
                    client.send((b64_data + "\n").encode('utf-8'))
                else:
                    print(f"❌ Файл {filename} не найден.")
            else:
                client.send((msg + '\n').encode('utf-8'))
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        client.close()

if __name__ == "__main__":
    main()