"""Desktop entry point for the offline CCU reader."""
import asyncio
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from bleak.exc import BleakError

from reader.cli import read_bike_code, read_photo, valid_code
from reader.decode import format_power_on_time

SURFACE = "#edf2f8"
INK = "#142641"
MUTED = "#475972"
BLUE = "#2458a6"
DISPLAY = "#10213b"
AMBER = "#ffce78"


def build_window(root):
    root.title("Yamaha CCU Reader")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TFrame", background=SURFACE)
    style.configure("TLabel", background=SURFACE, foreground=INK)
    style.configure("Title.TLabel", font=("Helvetica", 26, "bold"))
    style.configure("Heading.TLabel", font=("Helvetica", 13, "bold"))
    style.configure("Help.TLabel", foreground=MUTED)
    style.configure("Display.TFrame", background=DISPLAY)
    style.configure("Display.TLabel", background=DISPLAY, foreground="#cedcf0")
    style.configure("Distance.TLabel", background=DISPLAY, foreground=AMBER,
                    font=("Courier", 34, "bold"))
    style.configure("Error.TLabel", foreground="#9e281e")
    style.configure("TEntry", padding=(9, 7), foreground=INK, fieldbackground="white")
    style.map("TEntry", bordercolor=[("focus", BLUE)])
    style.configure("TButton", padding=(12, 8), background="#dfe8f4", foreground=INK)
    style.map("TButton", background=[("active", "#cdddf2")])
    style.configure("Primary.TButton", background=BLUE, foreground="white")
    style.map("Primary.TButton", background=[("disabled", "#526783"), ("active", "#17437f")],
              foreground=[("disabled", "#edf2f8"), ("!disabled", "white")])

    panel = ttk.Frame(root, padding=(26, 22))
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, style="Title.TLabel", text="Yamaha CCU Reader").pack(anchor="w")
    ttk.Label(panel, style="Help.TLabel", text="Check mileage and ECU power-on time over Bluetooth.").pack(anchor="w")

    display = ttk.Frame(panel, style="Display.TFrame", padding=(20, 16))
    display.pack(fill="x", pady=(20, 18))
    source = tk.StringVar(value="CCU odometer")
    distance = tk.StringVar(value="— km")
    power_on = tk.StringVar(value="ECU power-on time   —")
    ttk.Label(display, style="Display.TLabel", textvariable=source).pack(anchor="w")
    ttk.Label(display, style="Distance.TLabel", textvariable=distance).pack(anchor="w")
    ttk.Label(display, style="Display.TLabel", textvariable=power_on).pack(anchor="w", pady=(8, 0))

    ttk.Label(panel, style="Heading.TLabel", text="24 digits from the CCU QR code").pack(anchor="w")
    entry = ttk.Entry(panel, show="•")
    entry.pack(fill="x", pady=(6, 8))
    ttk.Label(panel, style="Help.TLabel", wraplength=440, justify="left", text=(
        "Keep the bike nearby with the ignition on and the engine off. Disconnect any other Bluetooth client first. "
        "Connecting the reader can replace an existing pairing."
    )).pack(anchor="w")

    actions = ttk.Frame(panel)
    actions.pack(fill="x", pady=(15, 9))
    status = tk.StringVar(value="Enter the code or choose a label photo (JPEG or PNG).")
    status_label = ttk.Label(panel, textvariable=status, style="Help.TLabel",
                             wraplength=440, justify="left")
    status_label.pack(anchor="w", fill="x", ipady=3)
    results = queue.Queue()

    def set_status(message, *, error=False):
        status.set(message)
        status_label.configure(style="Error.TLabel" if error else "Help.TLabel")

    def poll():
        try:
            reading, error = results.get_nowait()
        except queue.Empty:
            root.after(100, poll)
            return

        for control in controls:
            control.state(["!disabled"])
        if error:
            set_status(error, error=True)
            entry.focus_set()
            return
        distance.set(f"{reading.mileage:,.1f} km")
        duration = format_power_on_time(reading.power_on_seconds) if reading.power_on_seconds is not None else "Unavailable"
        power_on.set(f"ECU power-on time   {duration}")
        entry.delete(0, tk.END)
        set_status("Reading complete. Compare this distance with the bike’s dash.")

    def start(photo=False):
        path = None
        digits = entry.get().strip()
        if photo:
            path = filedialog.askopenfilename(parent=root, filetypes=[("Label photo", "*.png *.jpg *.jpeg")])
            if not path:
                return
        elif not valid_code(digits):
            set_status("Enter all 24 digits from the CCU QR code or choose a clear label photo.", error=True)
            entry.focus_set()
            return

        for control in controls:
            control.state(["disabled"])
        source.set("CCU odometer")
        distance.set("— km")
        power_on.set("ECU power-on time   —")
        set_status("Reading the label photo and connecting over Bluetooth…" if path else
                   "Reading the CCU over Bluetooth. Keep the bike nearby…")

        def worker():
            try:
                code = read_photo(path) if path else digits
                reading = asyncio.run(read_bike_code(code))
            except TimeoutError:
                message = "Bluetooth timed out. Keep the bike nearby, check the ignition and try again."
            except (BleakError, OSError):
                message = "Bluetooth couldn’t connect. Check Bluetooth, app permission and other connections to the bike."
            except (ValueError, RuntimeError) as error:
                message = str(error) or "The reader couldn’t get an odometer reading. Try again with the bike nearby."
            except Exception:
                message = "The reading failed unexpectedly. Try again with the bike nearby."
            else:
                results.put((reading, None))
                return
            results.put((None, message))

        threading.Thread(target=worker, daemon=True).start()
        root.after(100, poll)

    def show_example():
        source.set("Example odometer reading")
        distance.set("12,345.6 km")
        power_on.set("ECU power-on time   286 h 42 min")
        set_status("Sample data. To read your bike, enter its code or choose a label photo.")

    read_button = ttk.Button(actions, text="Read bike", style="Primary.TButton", command=start)
    photo_button = ttk.Button(actions, text="Choose photo…", command=lambda: start(photo=True))
    example_button = ttk.Button(actions, text="Show example", command=show_example)
    read_button.pack(side="left")
    photo_button.pack(side="left", padx=(8, 0))
    example_button.pack(side="right", padx=(14, 0))
    controls = (entry, read_button, photo_button, example_button)
    entry.bind("<Return>", lambda event: read_button.invoke())
    entry.focus_set()
    root.update_idletasks()
    root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())


def main():
    root = tk.Tk()
    if sys.argv[1:] == ["--self-test"]:
        from PIL import Image
        import zxingcpp

        root.withdraw()
        build_window(root)
        qr = zxingcpp.create_barcode("1" * 24, zxingcpp.BarcodeFormat.QRCode)
        qr_image = zxingcpp.write_barcode_to_image(qr)
        with Image.frombuffer("L", (qr_image.shape[1], qr_image.shape[0]), bytes(qr_image)) as photo:
            decoded = zxingcpp.read_barcode(photo)
        root.destroy()
        if decoded is None or decoded.text != "1" * 24:
            raise RuntimeError("Bundled QR decoder failed its self-test")
        return

    build_window(root)
    root.mainloop()


if __name__ == "__main__":
    main()
