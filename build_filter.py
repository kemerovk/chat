import platform, subprocess, sys

src = "filter.cpp"
system = platform.system().lower()

if system == "windows":
    out = "filter.dll"
    cmd = ["g++", "-shared", "-o", out, src]
elif system == "darwin":
    out = "filter.dylib"
    cmd = ["g++", "-shared", "-undefined", "dynamic_lookup", "-o", out, src]
else:
    out = "filter.so"
    cmd = ["g++", "-shared", "-fPIC", "-o", out, src]

print(f"Сборка для {system} → {out}")
try:
    subprocess.run(cmd, check=True)
    print("✅ Готово!")
except FileNotFoundError:
    print("❌ Установите g++")
except subprocess.CalledProcessError as e:
    print("❌ Ошибка:", e)