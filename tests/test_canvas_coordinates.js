const assert = require("node:assert/strict");
const { pointFromClient } = require("../src/system/app/static/canvas_coordinates.js");

const letterboxed = {
  left: 30, top: 40, width: 1000, height: 620, pixelWidth: 2560, pixelHeight: 1920,
};
const scale = 620 / 1920;
const padX = (1000 - 2560 * scale) / 2;
assert.deepEqual(pointFromClient({ ...letterboxed, clientX: 30 + padX + 1280 * scale,
                                  clientY: 40 + 960 * scale }), [1280, 960]);
assert.equal(pointFromClient({ ...letterboxed, clientX: 35, clientY: 350 }), null);

const zoomed = { left: -500, top: -900, width: 4000, height: 3000,
                 pixelWidth: 2560, pixelHeight: 1920 };
assert.deepEqual(pointFromClient({ ...zoomed, clientX: 1500, clientY: 600 }), [1280, 960]);
console.log("Canvas coordinate mapping: 3 checks passed");
