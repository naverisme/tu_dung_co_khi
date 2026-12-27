/* Map browser clicks to native image pixels, including object-fit letterboxing. */
((root) => {
  function pointFromClient({ clientX, clientY, left, top, width, height, pixelWidth, pixelHeight }) {
    if (!(width > 0 && height > 0 && pixelWidth > 0 && pixelHeight > 0)) return null;
    const scale = Math.min(width / pixelWidth, height / pixelHeight);
    const padX = (width - pixelWidth * scale) / 2;
    const padY = (height - pixelHeight * scale) / 2;
    const x = (clientX - left - padX) / scale;
    const y = (clientY - top - padY) / scale;
    if (x < 0 || y < 0 || x >= pixelWidth || y >= pixelHeight) return null;
    return [x, y];
  }
  root.VisionCanvasCoordinates = { pointFromClient };
  if (typeof module !== "undefined" && module.exports) module.exports = { pointFromClient };
})(typeof window !== "undefined" ? window : globalThis);
