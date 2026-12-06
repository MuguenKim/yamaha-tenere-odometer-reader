# Yamaha Ténéré 700 World Raid Odometer Reader

Check the mileage of a used Yamaha Ténéré 700 World Raid by reading its odometer over Bluetooth from the bike’s Communication Control Unit (CCU). You can compare the reported distance with the dash, the seller’s listing and the service history. A mileage discrepancy is a reason to look closer.

## 1. Odometer reader

**Try it on your Yamaha.** The reader has only been tested on a **2022 Ténéré 700 World Raid** using a Mac. Other Yamaha models with a compatible CCU are expected to work and still need testing. Please share your model, year, operating system, and result in an issue. Keep your QR code and vehicle identifiers private.

Download the reader for your system from [GitHub Releases](https://github.com/MuguenKim/yamaha-tenere-odometer-reader/releases/latest). The desktop packages bundle Python and the reader’s dependencies.

| Platform | Open |
| --- | --- |
| macOS · Apple silicon or Intel | Extract the ZIP and open **CCU Reader.app**. The build is ad-hoc signed and has no Apple notarization. |
| Windows 11 · x64 | Run **CCU-Reader-windows-x64.exe**. The build is unsigned. |
| Linux · x64 | Extract the tarball and run **CCU Reader**. The package targets Ubuntu 22.04 or newer with a graphical session and a running BlueZ service. |

**What you need:** A nearby computer with Bluetooth Low Energy (BLE) and Bluetooth permission, and the 24-digit QR code on the bike’s CCU label or a clear JPEG or PNG of that label.

1. Switch on the ignition with the engine off. Disconnect any other Bluetooth client from the motorcycle.
2. Open the reader and enter the code or select the photo.
3. Read the distance in kilometres. Registering the reader can replace an existing pairing.

### How it works

```mermaid
flowchart TB
    Dash["Instrument cluster · displays its own odometer"]
    ECU["ECU · engine control unit"]
    CCU["CCU · reports the odometer"]
    Scan["Standard scan tool · no distance shown during testing"]
    Reader["CCU Reader · displays distance in kilometres"]

    Dash --> ECU --> CCU
    ECU -. Diagnostics .-> Scan
    CCU == Bluetooth ==> Reader

    classDef bike fill:#20324a,stroke:#849bb8,color:#fff
    classDef scan fill:#fff3da,stroke:#b7791f,color:#54340a
    classDef reader fill:#d4f5e9,stroke:#168567,color:#064b3c,stroke-width:3px
    class Dash,ECU,CCU bike
    class Scan scan
    class Reader reader
    linkStyle 3 stroke:#168567,stroke-width:4px
```

The diagram shows the connection path. The CCU’s Bluetooth report is the source of the laptop reading. Which module permanently stores the lifetime total remains unverified.

### Run from source

Use Python 3.10 or later. From the repository root, run the following in a virtual environment.

```sh
python -m pip install -r requirements.txt
python -m reader.cli
```

For the desktop window, run `python -m reader.desktop` with Tkinter installed. To enable QR photos, run `python -m pip install -r reader/requirements-photo.txt`.

## 2. Live dashboard · Work in progress

With the source dependencies installed, run `python -m dashboard.server`, enter the CCU code and open [the local dashboard](http://127.0.0.1:8765). It shows live distance and experimental sensor readings.

Run the hardware-independent tests with `python -m unittest discover -s tests -v`. The [packaging workflow](.github/workflows/package.yml) builds and checks the desktop packages on their target platforms.
