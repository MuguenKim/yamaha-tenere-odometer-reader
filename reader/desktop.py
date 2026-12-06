"""Desktop entry point for the offline CCU reader."""
import asyncio
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from reader.cli import read_code, read_photo


def main():
    root = tk.Tk()
    if sys.argv[1:] == ["--self-test"]:
        from PIL import Image
        import zxingcpp

        qr = zxingcpp.create_barcode("1" * 24, zxingcpp.BarcodeFormat.QRCode)
        qr_image = zxingcpp.write_barcode_to_image(qr)
        with Image.frombuffer("L", (qr_image.shape[1], qr_image.shape[0]), bytes(qr_image)) as photo:
            decoded = zxingcpp.read_barcode(photo)
        root.destroy()
        if decoded is None or decoded.text != "1" * 24:
            raise RuntimeError("Bundled QR decoder failed its self-test")
        return
    root.title("Yamaha CCU Odometer Reader")
    panel = ttk.Frame(root, padding=20)
    panel.pack()
    ttk.Label(panel, text="Enter the 24-digit CCU code or choose a label photo.").pack()
    entry = ttk.Entry(panel, show="•", width=30)
    entry.pack(pady=8)
    ttk.Label(panel, text="Switch the ignition on. Registration may replace an existing pairing.").pack()
    status = tk.StringVar()
    results = queue.Queue()

    def poll():
        try:
            message = results.get_nowait()
        except queue.Empty:
            root.after(100, poll)
            return
        status.set(message)
        for button in buttons:
            button.state(["!disabled"])

    def start(photo=False):
        path = filedialog.askopenfilename(filetypes=[("Label photo", "*.png *.jpg *.jpeg"), ("All files", "*")]) if photo else None
        if photo and not path:
            return
        digits = entry.get().strip()
        entry.delete(0, tk.END)
        for button in buttons:
            button.state(["disabled"])
        status.set("Looking for your motorcycle…")

        def worker():
            try:
                mileage = asyncio.run(read_code(read_photo(path) if path else digits))
                message = f"CCU odometer   {mileage:,.1f} km"
            except Exception as error:
                message = str(error) or "Bluetooth timed out. Check the ignition and try again."
            results.put(message)

        threading.Thread(target=worker, daemon=True).start()
        root.after(100, poll)

    buttons = [ttk.Button(panel, text="Read odometer", command=start),
               ttk.Button(panel, text="Choose photo…", command=lambda: start(True))]
    for button in buttons:
        button.pack(pady=3)
    ttk.Label(panel, textvariable=status, wraplength=360).pack(pady=8)
    root.mainloop()


if __name__ == "__main__":
    main()
