# Courier POD Billing — Mobile-to-Laptop Mini Prototype

A local-first demonstration of the connection you asked to see: scan a barcode using an Android phone, send the docket number over your local Wi-Fi to the Flask app on your laptop, and see it appear in the laptop dashboard's **Incoming mobile scans** list.

## What works in this mini prototype
- Laptop dashboard at `/`.
- Phone scanner page at `/scan`.
- Phone camera photo capture using the phone's file/camera picker; the browser tries to decode the barcode from the captured image using ZXing.
- Manual docket entry on the phone if the barcode photo cannot be decoded.
- Phone sends the docket number to the laptop over the same Wi-Fi network.
- Laptop dashboard polls for incoming scans and displays them automatically.
- Click an incoming scan to load its docket number into the shipment form.
- Select a client and save the shipment to SQLite.
- Duplicate docket protection.
- Unknown weight, booking date, destination and amount can remain blank.
- Export one Excel file for one selected client and month.

## What is not included
- No DTDC API or live tracking integration.
- No automatic handwritten client-name recognition.
- No automatic weight extraction.
- No OCR for the whole POD. The phone camera step is for barcode capture only.
- This is a local demo, not a secure production deployment or multi-user internet service.

## Windows 10 setup

1. Install Python 3.11+ from https://www.python.org/downloads/ (select **Add Python to PATH**).
2. Extract this ZIP to a folder such as `C:\CourierPOD`.
3. Open Command Prompt in that folder.
4. Run:

   ```bat
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```

5. On the laptop, open Chrome and visit `http://127.0.0.1:5000`.

## Connect the phone to the laptop

1. Connect the phone and laptop to the **same Wi-Fi network**.
2. On the laptop, open Command Prompt in another window and run `ipconfig`.
3. Find the laptop's Wi-Fi **IPv4 Address**, for example `192.168.1.25`.
4. On the phone, open Chrome and visit `http://192.168.1.25:5000/scan` (replace the example IP with your laptop's actual IPv4 address).
5. If Windows asks about firewall access, allow Python on **Private networks** only. If it does not ask and the phone cannot connect, allow inbound TCP port 5000 for Private networks in Windows Defender Firewall.
6. Keep the laptop dashboard open. On the phone, tap **Open camera and scan POD**, take a clear photo of the barcode, check the detected docket number, and tap **Send to laptop**.
7. The docket should appear in **Incoming mobile scans** on the laptop within about two seconds. Click **Use this docket**, select the client and save.

### Important camera note
This demo uses the phone's camera/file picker to take a photo and decode that photo. It does not use live browser camera streaming, so it avoids the common HTTP-versus-HTTPS camera permission restriction on local Wi-Fi. The ZXing browser library is loaded from a public CDN, so the phone needs internet access to load that library. If it fails, type the docket number manually on the phone page.

## Demo client records
The first launch creates two clearly labelled demo clients: Sharma Electronics and ABC Traders. Add your real clients from the laptop dashboard after testing. For a clean start, you can stop the app and delete `courier_billing.db`; the app will recreate it with the demo clients on next launch.

## Data and safety
- All shipment/client data is stored in `courier_billing.db` in this folder.
- Keep regular copies of that database file.
- Use dummy PODs for the first test.
- Do not enter DTDC passwords in this prototype.
- Do not automate or bypass DTDC login, CAPTCHA or website access restrictions.
