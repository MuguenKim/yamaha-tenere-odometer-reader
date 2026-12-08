# Yamaha Ténéré 700 World Raid Odometer Reader

Read the mileage reported by a Yamaha Ténéré 700 World Raid over Bluetooth from a nearby laptop. Use the reading alongside the dash, seller’s listing and service history when looking at a used bike.

**Tested on a 2022 Ténéré 700 World Raid using a Mac.** The other desktop builds and other Yamaha model years need real-bike reports. [Share a compatibility result](https://github.com/MuguenKim/yamaha-tenere-odometer-reader/issues/new?template=compatibility.md) if you try it.

## Download the desktop reader

The installers from [GitHub Releases](https://github.com/MuguenKim/yamaha-tenere-odometer-reader/releases/latest) include Python and the reader’s dependencies.

| Platform | Download and run |
| --- | --- |
| macOS | [Apple silicon ZIP](https://github.com/MuguenKim/yamaha-tenere-odometer-reader/releases/latest/download/CCU-Reader-macos-arm64.zip) or [Intel ZIP](https://github.com/MuguenKim/yamaha-tenere-odometer-reader/releases/latest/download/CCU-Reader-macos-x64.zip). Extract and open **CCU Reader.app**. The build is ad-hoc signed and has no Apple notarization. |
| Windows 11 | [Download the x64 executable](https://github.com/MuguenKim/yamaha-tenere-odometer-reader/releases/latest/download/CCU-Reader-windows-x64.exe). The build is unsigned. |
| Linux | [Download the x64 tarball](https://github.com/MuguenKim/yamaha-tenere-odometer-reader/releases/latest/download/CCU-Reader-linux-x64.tar.gz). Extract it and run **CCU Reader**. The build targets Ubuntu 22.04 or newer with a graphical session and a running BlueZ service. |

## Read a bike

You’ll need a laptop with Bluetooth Low Energy (BLE), Bluetooth permission for the app, and the 24 digits from the QR code on the bike’s Communication Control Unit (CCU). You can also use a clear JPEG or PNG of the label.

1. Switch on the ignition with the engine off. Disconnect any other Bluetooth client from the motorcycle.
2. Open the reader and enter the code or select the photo.
3. Read the distance in kilometres. Registering the reader can replace an existing pairing.

The development build also shows **ECU power-on time** when the bike sends the counter. It measures accumulated time with the ECU powered and can include time with the ignition on and the engine off.

![A three-step walkthrough of the development build using sample mileage and ECU power-on time](docs/reader-walkthrough.gif)

[Download the 20-second walkthrough (MP4)](docs/reader-walkthrough.mp4?raw=true)

## How it works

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

## Run from source

Use Python 3.10 or later. From the repository root, run the following in a virtual environment.

```sh
python -m pip install -r requirements.txt
python -m reader.cli
```

For the desktop window, run `python -m reader.desktop` with Tkinter installed. Select **Show example** to try the current development build without a bike. To enable QR photos, run `python -m pip install -r reader/requirements-photo.txt`.

## Experimental live dashboard

With the source dependencies installed, run `python -m dashboard.server`, enter the CCU code and open [the local dashboard](http://127.0.0.1:8765). It shows live distance and experimental sensor readings.

Run the hardware-independent tests with `python -m unittest discover -s tests -v`. The [packaging workflow](.github/workflows/package.yml) builds and checks the desktop packages on their target platforms.
