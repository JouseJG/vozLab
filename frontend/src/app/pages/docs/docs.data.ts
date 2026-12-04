/**
 * docs.data.ts — Contenido de la página de documentación.
 *
 * SISTEMA DE EDICION:
 *  - Cada objeto = una seccion. Aparece en el indice y en la pagina en el
 *    mismo orden en que lo defines. Anadir/quitar/reordenar = mover objetos.
 *  - `id`: ancla (para enlaces internos tipo /docs#endpoints). Unico.
 *  - `titulo`: texto del indice y del <h2>.
 *  - `cuerpo`: HTML de la seccion (se renderiza tal cual, sin el <h2>).
 *
 * REGLAS del HTML en `cuerpo`:
 *  - Etiqueta el texto con <p>, <ul><li>, <table class="params">, <pre><code>,
 *    <h3> subtitulos, <span class="metodo post|get"> para el metodo HTTP.
 *  - En los ejemplos, escribe < como &lt; y > como &gt; (evita que el navegador
 *    interprete &lt;ID&gt; como una etiqueta). Y & como &amp;.
 *  - Las llaves { } van literales (no hacen falta entidades).
 */

export interface Seccion {
  id: string;
  titulo: string;
  cuerpo: string;
}

const T_HEAD = `<table class="params"><thead><tr><th>Campo</th><th>Tipo</th><th>Defecto</th><th>Descripción</th></tr></thead><tbody>`;
const Q_HEAD = `<table class="params"><thead><tr><th>Parámetro</th><th>Dónde</th><th>Defecto</th><th>Descripción</th></tr></thead><tbody>`;
const F_HEAD = `<table class="params"><thead><tr><th>Query</th><th>Descripción</th></tr></thead><tbody>`;

export const SECCIONES: Seccion[] = [
  {
    id: 'acceso',
    titulo: 'Acceso y clave de API',
    cuerpo: `
<p>
  VozLab es una aplicación <strong>solo por invitación</strong>. Al crearte la
  cuenta recibes un correo con tu acceso; inicia sesión en la web y genera tus
  claves desde <a href="/mi-cuenta">Mi cuenta → Claves de API</a>.
</p>
<p>
  Todas las llamadas se autentican con la cabecera <code>x-api-key</code>. El
  valor completo solo se muestra <strong>una vez</strong> al crearla: guárdala.
</p>
<pre><code>curl -H "x-api-key: voz_xxxxxxxx" http://localhost:8000/models</code></pre>
<p class="nota">
  En producción sustituye <code>http://localhost:8000</code> por la URL de tu
  servidor. Cada usuario tiene un <strong>límite de peticiones</strong>;
  superarlo devuelve <code>429</code>.
</p>
`,
  },
  {
    id: 'conceptos',
    titulo: 'Conceptos previos',
    cuerpo: `
<ul>
  <li><strong>Modelo</strong>: una voz que puedes usar (las voces stock tipo <code>af_heart</code> o las que entrenas tú). Se identifica por un <code>model_id</code>.</li>
  <li><strong>Máscara de id</strong>: los <code>id</code> de la API son máscaras públicas (UUID), no los ids internos. Úsalos tal cual.</li>
  <li><strong>Tipo</strong>: un modelo es <code>TTS</code> (texto a voz) o <code>VC</code> (conversión de voz). Usa el endpoint que corresponda.</li>
  <li><strong>Asíncrono</strong>: generar y entrenar tardan; se encolan y se consultan por estado (ver <a href="/docs#flujo">flujo asíncrono</a>).</li>
</ul>
<p>Los listados vienen siempre <strong>paginados</strong> con esta forma:</p>
<pre><code>{ "page": 1, "limit": 20, "total": 128, "pages": 7, "items": [ … ] }</code></pre>
`,
  },
  {
    id: 'flujo',
    titulo: 'Flujo asíncrono',
    cuerpo: `
<p>
  <code>POST</code> encola el trabajo y devuelve una <code>id</code> al instante.
  Luego consultas con <code>GET</code> repetidamente hasta que el estado cambie:
</p>
<pre><code>status:   pending  -&gt;  processing  -&gt;  completed | error</code></pre>
<ol>
  <li>Haz <code>POST</code> y guarda el <code>infers_id</code> (o <code>models_id</code>) devuelto.</li>
  <li>Consulta el estado cada ~1,5–3 s.</li>
  <li>Cuando sea <code>completed</code>, usa el resultado (<code>file_url</code> o el modelo ya usable).</li>
  <li>Si es <code>error</code>, revisa el mensaje: aparece en <code>file_url</code> con prefijo <code>error:</code>.</li>
</ol>
`,
  },
  {
    id: 'endpoints',
    titulo: 'Endpoints',
    cuerpo: `
<article>
  <h3><span class="metodo post">POST</span> <code>/inference_tts</code></h3>
  <p>Síntesis de voz (texto → audio). Cabecera <code>Content-Type: application/json</code>.</p>
  ${T_HEAD}
    <tr><td><code>text</code></td><td>string</td><td>—</td><td>Texto a locutar. Obligatorio.</td></tr>
    <tr><td><code>model_id</code></td><td>string</td><td>—</td><td>Máscara del modelo TTS. Obligatorio.</td></tr>
    <tr><td><code>speed</code></td><td>number</td><td>1.0</td><td>Velocidad de 0.5 a 2.0.</td></tr>
    <tr><td><code>split</code></td><td>string</td><td>+p</td><td>División: <code>""</code>, <code>+p</code> (párrafos), <code>+punc</code>, <code>+|</code>, <code>+p|</code>.</td></tr>
    <tr><td><code>pitch_shift</code></td><td>number</td><td>0</td><td>Tono, de −5 a +5 semitonos.</td></tr>
    <tr><td><code>phonemes</code></td><td>string|null</td><td>null</td><td>IPA para saltarse la conversión grafía→fonema (avanzado).</td></tr>
  </tbody></table>
  <p><strong>Petición</strong></p>
  <pre><code>curl -X POST http://localhost:8000/inference_tts \\
  -H "x-api-key: voz_xxxxxxxx" -H "Content-Type: application/json" \\
  -d '{ "text": "Hola mundo", "model_id": "&lt;ID&gt;", "speed": 1.0, "split": "+p" }'</code></pre>
  <p><strong>Respuesta</strong> (inmediata, trabajo encolado)</p>
  <pre><code>{ "infers_id": "9c1f…", "infer_type": "TTS", "status": "pending", "job_start_time": "2026-01-01T10:00:00Z" }</code></pre>
</article>

<article>
  <h3><span class="metodo post">POST</span> <code>/inference_vc</code></h3>
  <p>Conversión de voz (cambiar el timbre de un audio). <code>multipart/form-data</code>.</p>
  ${Q_HEAD}
    <tr><td><code>audioInfer</code></td><td>file</td><td>—</td><td>Audio de entrada: wav, mp3 o flac. Obligatorio.</td></tr>
    <tr><td><code>modelId</code></td><td>query</td><td>—</td><td>Máscara del modelo VC. Obligatorio.</td></tr>
    <tr><td><code>indexRate</code></td><td>query</td><td>0.76</td><td>0–1. Cuanto más alto, más se ciñe al timbre del dataset.</td></tr>
    <tr><td><code>rmsMixRate</code></td><td>query</td><td>1</td><td>0–1. Mezcla del volumen de la voz de entrada.</td></tr>
    <tr><td><code>filterRadius</code></td><td>query</td><td>3</td><td>0–7. Suavizado de la curva de tono (F0).</td></tr>
  </tbody></table>
  <p><strong>Petición</strong></p>
  <pre><code>curl -X POST "http://localhost:8000/inference_vc?modelId=&lt;ID&gt;&amp;indexRate=0.75" \\
  -H "x-api-key: voz_xxxxxxxx" -F "audioInfer=@entrada.wav"</code></pre>
  <p><strong>Respuesta</strong></p>
  <pre><code>{ "infers_id": "a7d0…", "infer_type": "VC", "status": "pending", "job_start_time": "…" }</code></pre>
</article>

<article>
  <h3><span class="metodo get">GET</span> <code>/inference/&lt;ID&gt;</code></h3>
  <p>Estado y resultado de una inferencia. Si está <code>completed</code>, <code>file_url</code> es una URL descargable temporal (5 h).</p>
  ${F_HEAD}
    <tr><td><code>infers_id</code></td><td>Máscara (la misma que pasaste).</td></tr>
    <tr><td><code>infer_type</code></td><td><code>TTS</code> o <code>VC</code>.</td></tr>
    <tr><td><code>status</code></td><td><code>pending</code> · <code>processing</code> · <code>completed</code> · <code>error</code>.</td></tr>
    <tr><td><code>model_name</code></td><td>Nombre del modelo usado.</td></tr>
    <tr><td><code>file_url</code></td><td>URL del wav (solo si <code>completed</code>; si no, <code>null</code>).</td></tr>
    <tr><td><code>job_start_time</code> · <code>job_end_time</code></td><td>Marcas de tiempo ISO.</td></tr>
  </tbody></table>
  <p><strong>Respuesta</strong></p>
  <pre><code>{ "infers_id": "9c1f…", "infer_type": "TTS", "status": "completed", "model_name": "af_heart", "file_url": "https://…/resultado.wav?…" }</code></pre>
</article>

<article>
  <h3><span class="metodo get">GET</span> <code>/inference</code></h3>
  <p>Listado paginado de tus inferencias. Filtros por query:</p>
  ${F_HEAD}
    <tr><td><code>page</code> · <code>limit</code></td><td>Paginación (limit máx. 100).</td></tr>
    <tr><td><code>type</code></td><td><code>TTS</code> o <code>VC</code>.</td></tr>
    <tr><td><code>status</code></td><td>Uno de los estados.</td></tr>
    <tr><td><code>search</code></td><td>Búsqueda por el texto locutado.</td></tr>
    <tr><td><code>sort</code></td><td><code>asc</code> o <code>desc</code> por fecha.</td></tr>
  </tbody></table>
  <pre><code>curl -H "x-api-key: voz_xxxxxxxx" "http://localhost:8000/inference?status=completed&amp;limit=5"</code></pre>
</article>

<article>
  <h3><span class="metodo get">GET</span> <code>/models</code> · <code>/models/&lt;ID&gt;</code></h3>
  <p>
    Catálogo de modelos que puedes usar (públicos + los tuyos). Sirve para
    localizar un <code>model_id</code> y para comprobar el estado de un
    entrenamiento. Filtros: <code>type</code>, <code>status</code>, <code>search</code>,
    <code>page</code>, <code>limit</code>, <code>sort</code>.
  </p>
  <p><strong>Item de <code>/models</code></strong></p>
  <pre><code>{ "models_id": "5e2a…", "name": "af_heart", "model_type": "TTS", "is_public": true, "lang": "a", "status": "completed" }</code></pre>
</article>

<article>
  <h3><span class="metodo post">POST</span> <code>/train_vc</code></h3>
  <p>
    Lanza un entrenamiento VC. <code>multipart/form-data</code> con el dataset
    (ver <a href="/docs#dataset">preparación</a>) y parámetros por query (ver
    <a href="/docs#parametros">parámetros</a>). Devuelve la máscara del <em>futuro</em>
    modelo; sigue su progreso con <code>GET /models/&lt;ID&gt;</code>.
  </p>
  <p><strong>Petición</strong></p>
  <pre><code>curl -X POST "http://localhost:8000/train_vc?name=MiVoz&amp;epochs=100&amp;batchSize=4&amp;sampleRate=40000" \\
  -H "x-api-key: voz_xxxxxxxx" \\
  -F "dataset=@a.wav" -F "dataset=@b.wav" -F "dataset=@c.wav"</code></pre>
  <p><strong>Respuesta</strong></p>
  <pre><code>{ "models_id": "7b3d…", "trains_id": "7b3d…", "wavs": 3, "status": "pending", "job_start_time": "…" }</code></pre>
  <p class="nota">
    Al terminar, ese <code>models_id</code> pasa a <code>completed</code> y ya
    sirve para <code>POST /inference_vc</code>.
  </p>
</article>
`,
  },
  {
    id: 'ejemplo',
    titulo: 'Ejemplo completo (TTS)',
    cuerpo: `
<p>Sintetizar, esperar a que termine y descargar el resultado en un solo bloque:</p>
<pre><code>KEY="voz_xxxxxxxx"; API="http://localhost:8000"

# 1) encolar la síntesis
id=$(curl -s -X POST "$API/inference_tts" -H "x-api-key: $KEY" \\
     -H "Content-Type: application/json" \\
     -d '{ "text": "Hola desde la API", "model_id": "&lt;ID&gt;" }' | jq -r .infers_id)

# 2) esperar a que termine
while true; do
  st=$(curl -s -H "x-api-key: $KEY" "$API/inference/$id" | jq -r .status)
  [ "$st" = "completed" ] &amp;&amp; break
  [ "$st" = "error" ] &amp;&amp; { echo "error"; exit 1; }
  sleep 2
done

# 3) descargar el audio
url=$(curl -s -H "x-api-key: $KEY" "$API/inference/$id" | jq -r .file_url)
curl -o resultado.wav "$url"</code></pre>
`,
  },
  {
    id: 'errores',
    titulo: 'Códigos de estado y errores',
    cuerpo: `
${F_HEAD}
    <tr><td><code>400</code></td><td>Petición mal formada (audio no procesable, formato no admitido, fecha inválida…).</td></tr>
    <tr><td><code>401</code></td><td>Sin autenticar o sesión caducada.</td></tr>
    <tr><td><code>403</code></td><td><code>x-api-key</code> ausente/inválida, o el modelo no es tuyo/público.</td></tr>
    <tr><td><code>404</code></td><td>Recurso (modelo/inferencia) no encontrado.</td></tr>
    <tr><td><code>409</code></td><td>Conflicto (modelo aún no disponible, email duplicado…).</td></tr>
    <tr><td><code>422</code></td><td>Validación de parámetros (rango o tipo incorrecto).</td></tr>
    <tr><td><code>429</code></td><td>Límite de peticiones superado; baja la frecuencia.</td></tr>
  </tbody></table>
<p class="nota">Un trabajo con <code>status=error</code> deja el motivo en <code>file_url</code> con el prefijo <code>error:</code>.</p>
`,
  },
  {
    id: 'dataset',
    titulo: 'Preparar el dataset de entrenamiento VC',
    cuerpo: `
<p>
  Para entrenar una voz necesitas un <strong>dataset</strong>: varias grabaciones
  limpias de la voz objetivo. La calidad del modelo depende casi por completo de
  estos audios.
</p>
<h3>Formato</h3>
<ul>
  <li>Archivos <strong>WAV</strong> (PCM); el backend solo acepta <code>.wav</code>.</li>
  <li><strong>Mono</strong>, sin música de fondo, sin reverberación y sin ruido.</li>
  <li><strong>Una sola persona</strong> por modelo (sin diálogos ni otras voces).</li>
</ul>
<h3>Cantidad y duración</h3>
<ul>
  <li><strong>Mínimo 3</strong> archivos (el backend lo exige).</li>
  <li>Recomendado: <strong>30–100 clips</strong> y <strong>5–15 minutos</strong> de voz útil en total (30–60 min mejora el realismo).</li>
  <li>Cada clip de <strong>3–10 s</strong>, sin silencios largos al inicio/final.</li>
</ul>
<h3>Buenas prácticas</h3>
<ul>
  <li>Usa grabaciones del mismo micrófono/entorno para dar coherencia.</li>
  <li>Normaliza el volumen; evita picos y saturación.</li>
  <li>Silencia respiraciones fuertes, tos o ruidos.</li>
  <li>Voz natural y variada (no monótona ni leída como un robot).</li>
</ul>
<p class="nota">VC <strong>no</strong> necesita transcripciones: solo audio. Las transcripciones se usan para el entrenamiento de idiomas en TTS, no aquí.</p>
`,
  },
  {
    id: 'parametros',
    titulo: 'Parámetros de entrenamiento (VC)',
    cuerpo: `
${F_HEAD}
    <tr><td><code>name</code></td><td>Nombre del futuro modelo (1–100 car.). Aparecerá en tu lista de modelos.</td></tr>
    <tr><td><code>epochs</code></td><td>Pasadas sobre el dataset. Más ajuste, pero con exceso se sobreentrena (voz robótica). Para datasets pequeños, 100–200 suele sobrar. Defecto 100.</td></tr>
    <tr><td><code>batchSize</code></td><td>Trozos de audio a la vez (defecto 4). Más rápido con más memoria; si te falta, bájalo (1–2).</td></tr>
    <tr><td><code>sampleRate</code></td><td>Muestreo (defecto 40000): <code>32000</code> rápido, <code>40000</code> equilibrado, <code>48000</code> máxima calidad.</td></tr>
  </tbody></table>
<p class="nota">
  Valores fijos por plataforma (no configurables): <code>rvcVersion=v2</code>,
  <code>f0method=rmvpe</code>, <code>pitchGuidance=true</code>, guardado cada
  <code>epochs/10</code>, y el resultado se marca <code>is_public=true</code>.
</p>
<h3>¿Cuándo tocar cada uno?</h3>
<ul>
  <li><strong>Poca voz / voz robótica</strong> → más clips y sube <code>epochs</code> con moderación.</li>
  <li><strong>Voz rota / artefactos</strong> → sobreentrenamiento: baja <code>epochs</code>.</li>
  <li><strong>Falta de memoria</strong> → baja <code>batchSize</code>.</li>
  <li><strong>Máxima calidad, sin prisa</strong> → <code>sampleRate=48000</code>.</li>
</ul>
`,
  },
];
