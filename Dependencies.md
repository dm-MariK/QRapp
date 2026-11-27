# Зависимости -- Ubuntu 20.04 #

## С использованием «системного» python из репозиториев (Рекомендуется) ##
```bash
sudo apt-get install python3-tk python3-pil python3-pil.imagetk python3-qrcode python3-opencv python3-numpy
# нужен для работы модуля pyzbar
sudo apt-get install libzbar0
```

Пакета `python3-pyzbar` в Ubuntu 20.04 нет: на packages.ubuntu.com он есть только начиная с jammy (22.04 LTS), а для focal не собирался.
Сама `pyzbar` написана на чистом Python: через `ctypes` она обращается к системной `libzbar`. Компилировать ничего не нужно, нужна только сама библиотека, а она в 20.04 есть.
Решение -- поставить `.deb` из 22.04. Пакет не зависит от архитектуры: `python3-pyzbar 0.1.8-3.1 [universe]`, архитектура `all`, зависимости только `libzbar0` и `python3`. Поэтому он нормально встаёт и на 20.04. 
Нужно скачать `python3-pyzbar_0.1.8-3.1_all.deb` со страницы <packages.ubuntu.com/jammy/python3-pyzbar> и установить:
```bash
sudo apt-get install ./python3-pyzbar_0.1.8-3.1_all.deb
```

## Другие варианты ##

```bash
pip install qrcode pillow opencv-python numpy pyzbar
```

ЛИБО в `conda` окружении:
```bash
conda create -n qr -c conda-forge python=3.12 tk pillow numpy opencv qrcode pyzbar zbar
conda activate qr
```

------------------------------------------------------------------------------------

# Dependencies -- Ubuntu 20.04 #

## Using the "system" Python from the repositories (Recommended) ##
```bash
sudo apt-get install python3-tk python3-pil python3-pil.imagetk python3-qrcode python3-opencv python3-numpy
# Required for the pyzbar module to function
sudo apt-get install libzbar0
```

The `python3-pyzbar` package is not available for Ubuntu 20.04; according to packages.ubuntu.com, it only appears starting with Jammy (22.04 LTS) and was not built for Focal.
The `pyzbar` library itself is written in pure Python; it uses `ctypes` to interface with the system's `libzbar`. No compilation is required—only the library itself is needed, which is present in 20.04.
The solution is to install the `.deb` package from 22.04. The package is architecture-independent (`python3-pyzbar 0.1.8-3.1 [universe]`, architecture `all`) and only depends on `libzbar0` and `python3`. Consequently, it can be installed on 20.04 without any issues.
Download `python3-pyzbar_0.1.8-3.1_all.deb` from <packages.ubuntu.com/jammy/python3-pyzbar> and install it:
```bash
sudo apt-get install ./python3-pyzbar_0.1.8-3.1_all.deb
```

## Other options ##

```bash
pip install qrcode pillow opencv-python numpy pyzbar
```

OR in a `conda` environment:
```bash
conda create -n qr -c conda-forge python=3.12 tk pillow numpy opencv qrcode pyzbar zbar
conda activate qr
```
