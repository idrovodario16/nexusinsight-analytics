# Prefijos y escape de la exportación CSV

La demo exporta las filas filtradas como CSV con siete columnas. Cada campo va entre comillas dobles y las comillas interiores se duplican. La protección anterior ya añadía un apóstrofo ante `=`, `+`, `-`, `@`, tabulación y CR, pero omitía LF y los signos de ancho completo `＝`, `＋`, `－`, `＠`.

La corrección amplía esa lista a los once prefijos. Por ejemplo, el título válido `＝1+1` se conserva en el modelo/JSON y se exporta como `"'＝1+1"` en su celda CSV. LF se comprueba directamente en el serializador; la validación de títulos de la demo recorta espacios iniciales antes de almacenarlos. No se cambia esa regla de importación.

La [guía de OWASP sobre CSV Injection](https://community.owasp.org/attacks/CSV_Injection) identifica estos caracteres y advierte que el comportamiento depende de la aplicación y del idioma. El apóstrofo mantiene la estrategia existente; no se afirma protección universal ni persistencia de la protección al guardar y reabrir el archivo en una hoja de cálculo. La comprobación en Excel/LibreOffice y sus versiones/locales sigue pendiente. Las pruebas automatizadas inspeccionan el texto generado sin ejecutar fórmulas ni abrir archivos en una hoja de cálculo.

## Criterios verificables de esta entrega

- Los once prefijos iniciales añaden un único apóstrofo de protección.
- Comillas, separadores y saltos internos permanecen dentro de su campo CSV; texto ordinario mantiene su contenido.
- Exportar no modifica objetos originales, títulos JSON, revisión ni reimportación de eventos.
- Las trece regresiones y las pruebas existentes, build y CI pasan; incorporación revisada.

El CSV conserva las siete columnas y no se cambia el contrato de eventos, la API ni la persistencia. Core sigue independiente y mantiene su serializador actual; su interfaz pública exporta JSON. La mitigación de prefijos en CSV no completa los requisitos de seguridad, autenticación o auditoría.
