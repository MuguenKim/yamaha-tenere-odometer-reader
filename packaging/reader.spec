import sys
from pathlib import Path

name = 'CCU Reader'
mac = sys.platform == 'darwin'
root = Path(SPECPATH).resolve().parent
a = Analysis(
    [str(root / 'reader' / 'desktop.py')],
    pathex=[str(root)],
    excludes=['numpy', 'matplotlib', 'IPython'],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, *([] if mac else [a.binaries, a.datas]), name=name,
          exclude_binaries=mac, console=False)
if mac:
    folder = COLLECT(exe, a.binaries, a.datas, name=name)
    app = BUNDLE(folder, name=name + '.app', bundle_identifier='community.ccu.reader',
                 info_plist={'NSBluetoothAlwaysUsageDescription': 'Connect to your motorcycle to read its CCU odometer.',
                             'NSBluetoothPeripheralUsageDescription': 'Read your motorcycle odometer over Bluetooth.'})
