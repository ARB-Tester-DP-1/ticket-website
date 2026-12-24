// Ergaenzung, die Seite funktioniert auch ohne: verkleinert Fotos ueber 5 MB vor dem Senden.
"use strict";
const GRENZE = 5 * 1024 * 1024;

async function verkleinern(datei) {
  const bild = await createImageBitmap(datei, { imageOrientation: "from-image" });
  const faktor = Math.min(1, 3000 / Math.max(bild.width, bild.height));
  const flaeche = document.createElement("canvas");
  flaeche.width = Math.round(bild.width * faktor);
  flaeche.height = Math.round(bild.height * faktor);
  const stift = flaeche.getContext("2d");
  stift.fillStyle = "#fff";
  stift.fillRect(0, 0, flaeche.width, flaeche.height);
  stift.drawImage(bild, 0, 0, flaeche.width, flaeche.height);
  const inhalt = await new Promise((fertig) => flaeche.toBlob(fertig, "image/jpeg", 0.85));
  return new File([inhalt], datei.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
}

for (const feld of document.querySelectorAll("input[type=file]")) {
  feld.addEventListener("change", async () => {
    if (![...feld.files].some((d) => d.size > GRENZE)) return;
    const knopf = feld.form.querySelector("button.haupt");
    knopf.disabled = true;
    try {
      const liste = new DataTransfer();
      for (const d of feld.files) liste.items.add(d.size > GRENZE ? await verkleinern(d) : d);
      feld.files = liste.files;
    } catch {
      // Unveraendert lassen: der Server meldet dann "Groesser als 5 MB"
    }
    knopf.disabled = false;
  });
}
