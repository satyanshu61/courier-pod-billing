const photoInput = document.getElementById('podPhoto');
const docketInput = document.getElementById('docketValue');
const scanStatus = document.getElementById('scanStatus');
const sendStatus = document.getElementById('sendStatus');
const sendBtn = document.getElementById('sendBtn');

photoInput.addEventListener('change', async () => {
  const file = photoInput.files && photoInput.files[0];
  if (!file) return;
  scanStatus.textContent = 'Reading barcode from photo…';
  try {
    if (!window.ZXingBrowser) throw new Error('Barcode library did not load. Check phone internet and try again.');
    const imageUrl = URL.createObjectURL(file);
    const image = new Image();
    image.onload = async () => {
      try {
        const reader = new ZXingBrowser.BrowserMultiFormatReader();
        const result = await reader.decodeFromImageElement(image);
        docketInput.value = result.getText();
        scanStatus.textContent = 'Barcode detected. Check the number, then send it to the laptop.';
      } catch (err) {
        scanStatus.textContent = 'Could not read the barcode from this photo. Try a clearer photo or type the docket number below.';
      } finally {
        URL.revokeObjectURL(imageUrl);
      }
    };
    image.onerror = () => {
      URL.revokeObjectURL(imageUrl);
      scanStatus.textContent = 'Could not open that image. Please take another photo.';
    };
    image.src = imageUrl;
  } catch (err) {
    scanStatus.textContent = err.message || 'Scanner could not start.';
  }
});

sendBtn.addEventListener('click', async () => {
  const docket = docketInput.value.trim();
  if (!docket) {
    sendStatus.textContent = 'Enter or scan a docket number first.';
    sendStatus.className = 'error';
    return;
  }
  sendBtn.disabled = true;
  sendStatus.textContent = 'Sending to laptop…';
  try {
    const response = await fetch('/api/scans', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({docket_no: docket})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not send scan.');
    sendStatus.textContent = `Sent! ${data.docket_no} is now in the laptop's incoming scan list.`;
    sendStatus.className = 'ok';
    docketInput.value = '';
    photoInput.value = '';
  } catch (err) {
    sendStatus.textContent = err.message || 'Connection failed. Check that both devices use the same Wi-Fi.';
    sendStatus.className = 'error';
  } finally {
    sendBtn.disabled = false;
  }
});
