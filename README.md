# rama-render

Prueba de render de Blender en GitHub Actions (pieza 1 del Proyecto Rama).

- `escenas/prueba.py`: escena de prueba de 45 s armada solo con Python (máquina con engranes y pistón, muñeco liso, cámara en movimiento, luz y fondo HDRI).
- `scripts/descargar_polyhaven.py`: baja los recursos de [Poly Haven](https://polyhaven.com) (CC0) durante el render. No se guardan en el repositorio.
- `scripts/unir_y_revisar.py`: une los pedazos con ffmpeg y revisa que no haya cortes.
- `.github/workflows/render.yml`: se lanza a mano (Actions > Prueba de render > Run workflow). Reparte los cuadros en varios trabajos, renderiza con EEVEE y/o Cycles en Blender 5.3.0 oficial y entrega el video como archivo descargable.

Recursos de terceros: HDRI `studio_small_09` y modelos `barrel_03` y `metal_toolbox` de Poly Haven, licencia CC0.
