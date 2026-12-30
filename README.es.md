# Hunchcard

**Una forma prudente de que cualquier IA averigüe lo que necesita una persona, y lo pase sin convertir suposiciones en hechos.**

**[Prueba la demostración](https://manzanaresnietopablo-code.github.io/hunchcard/demo/)**: escribe como un cliente y mira lo que creen, hacen y preguntan dos IAs.

**[Para empresas, en una página](docs/EMPRESAS.es.md)** · [English](README.md) · [Otros idiomas](docs/languages) · [Especificación](SPEC.es.md) · Estado: 0.12, experimental

*Hunch* significa «corazonada» en inglés: una suposición a partir de pequeñas señales.

Cuando una IA lee «Da igual, ya lo hago yo», hace una suposición: ¿cansancio?, ¿enfado?, ¿prisa? Si la pasa como un hecho, la siguiente IA se la cree, y la que viene después ya está segura.

Una ficha Hunchcard lleva las **pruebas** en lugar de la conclusión:

- Quien la recibe recalcula lo que cree, así que repetir algo no lo hace más cierto.
- Lo que dice la persona gana a lo que cualquier IA ha deducido, si conoces a la IA que lo oyó.
- Una desconocida tiene un límite: una sola IA no puede convencer a las demás por su cuenta.
- No se comparte nada sin el acuerdo de la persona, y las suposiciones sobre emociones caducan en una hora salvo que se indique otra cosa.

No lee la mente ni hace que una IA sienta.

## Cuándo merece la pena

**Úsalo** cuando

- quieres que **un modelo barato haga casi todo el trabajo, y uno caro solo lo que haga falta**. En nuestra prueba, al caro le bastó con leer entre el 25 % y el 55 % de los mensajes, y el resultado fue casi el mismo;
- quien lee es **un modelo pequeño o un clasificador**: aprende hasta dónde creerlo y cuándo preguntar;
- **varias IAs** ven partes distintas de lo que cuenta una persona y no pueden, o no deben, compartirlo todo: empresas distintas, datos privados o pases de una herramienta a otra;
- **una persona toma el relevo de la IA** y necesita saber qué se sabe y con cuánta seguridad.

**No esperes que decida mejor** cuando un modelo potente lee toda la conversación. Claude Opus 5.6 decidió igual de bien él solo ([más abajo](#sirve-de-algo)). En ese caso solo te da la nota, la cuenta de cuántas veces acierta y un freno por si un día deja de acertar.

## Pónselo a tu IA

`Listener` funciona con cualquier modelo de lenguaje. Tu modelo valora lo que sugiere cada mensaje, y Hunchcard decide si actuar, preguntar, escuchar o llamar a una persona. Recuerda lo que preguntó, entiende «las dos», «ninguna» y «no es eso», separa varias necesidades y se da cuenta de cuándo pasan a otra.

```bash
pip install hunchcard
```

```python
from hunchcard import Listener, connect

needs = {"refund": "return a product or get their money back",
         "delivery": "know where an order is",
         "invoice": "get or correct an invoice"}
listener = Listener(needs, connect("https://example.com/v1", "name-of-your-model", key))

step = listener.hear("Well, three weeks and still nothing here")
step.act, step.ask       # needs to attend now, needs to ask about
listener.guide(step)     # the same in words, for the model that writes the answer
```

- **Empieza con una lista de necesidades ya hecha:** `Listener(**pack("clinic"), llm=mi_modelo)`. Hay seis: una tienda, una clínica, un hotel, una compañía de teléfono, una app y `talk`, para quien cuenta algo de su vida: ¿quiere un consejo o que le escuchen? Cambia lo que no encaje con lo tuyo. `talk` se apoya en [estudios publicados](docs/PERSONAS.es.md), y todavía no lo ha revisado ningún psicólogo.
- **Desde cualquier otro programa** (una web, n8n, Make, Zapier): `hunchcard serve --needs shop --url ... --model ...` responde por HTTP. Envía un mensaje a `/hear` y te dice qué hacer. Mira la [guía](docs/INTEGRATION.md#from-any-program-over-http), en inglés.
- **Hay cosas que son para una persona.** `to_person` son las necesidades que una IA no debe llevar, y `urgent` las que no pueden esperar a una pregunta. A quien está harto no se le pregunta una y otra vez. Quien toma el relevo recibe una nota, `note()`, con lo que se sabe y con cuánta seguridad, sin las palabras de la persona.
- **Paga menos:** `Listener(needs, modelo_barato, expert=modelo_caro)`. El caro solo lee un mensaje cuando, con el barato, tendría que preguntar o no estaría bastante seguro, y el barato aprende de ello.
- **Otra forma de llamar a tu modelo:** en lugar de `connect`, dale cualquier función que reciba un texto y devuelva otro.
- **Con MCP:** añade a tu asistente el comando `uvx --with "mcp>=2.4" hunchcard mcp`. Su herramienta `hear` hace lo mismo, y es el propio asistente quien valora los mensajes. Esta parte necesita Python 3.11; el resto funciona desde el 3.10.
- **En JavaScript:** [js/reader.js](js/reader.js) y [js/talk.js](js/talk.js). Los dos lenguajes se comprueban con las mismas conversaciones.
- **Deja que aprenda.** Al principio pregunta más de lo necesario. Dale a todas tus conversaciones la misma `Experience` y aprenderá de las respuestas cuánto valen sus corazonadas. Nadie tiene que etiquetar nada, y solo guarda números:

```python
from hunchcard import Experience

experience = Experience()
listener = Listener(needs, llm, experience=experience)   # la misma en todas las conversaciones
experience.merge(de_otra_ia)                             # y varias IAs pueden juntar la suya
```

**¿Mejora a tu modelo?** Averígualo con 61 clientes difíciles, inventados para esto. El mismo modelo hace el examen dos veces, decidiendo él solo y con Hunchcard:

```bash
export AI_KEY=...
hunchcard exam --url https://example.com/v1 --model nombre-de-tu-modelo
```

Todavía no lo hemos pasado con ningún modelo: la prueba con Claude de más abajo usó otras conversaciones. [Cuéntanos lo que te salga](https://github.com/manzanaresnietopablo-code/hunchcard/issues/new?template=results.md), bueno o malo.

## Pasar lo aprendido

```python
from hunchcard import Card, Claim, Consent, Evidence, decide, evidence_id

claim = Claim("emotion", {"tired": 0.4, "angry": 0.2, "fine": 0.4})
card = Card("person-7", "agent-a", consent=Consent(True, ["emotion"]), claims=[claim])

claim.observe(Evidence(evidence_id("chat", "msg-1"), "agent-a", "'I'll do it myself, as always'",
                       {"tired": 0.6, "angry": 0.6, "fine": 0.1}))

guess, confidence = card.best("emotion")   # ("tired", 0.56)
decide(confidence, harm=3).action          # "ask"
claim.correct("worried about a deadline", by="agent-a")
card.best("emotion")                       # ("worried about a deadline", 1.0)
```

La librería no depende de ninguna otra. Más formas de usarla:

- **Desde una conversación:** `listener.talk.card("cliente-7", agreed=True)` convierte lo aprendido en una ficha, con una suposición para cada necesidad.
- **LangGraph y otros:** mira la [guía de integración](docs/INTEGRATION.md), en inglés. Para ejecutar los ejemplos, clona el repositorio y prueba `python examples/two_agents.py`.
- **Otras IAs:** `hunchcard.a2a` transporta las fichas por el [protocolo Agent2Agent](https://a2a-protocol.org), y [js/hunchcard.js](js/hunchcard.js) tiene las reglas básicas en JavaScript.

## ¿Te serviría a ti?

Pruébalo con tus propias conversaciones, en tu ordenador. No se envía nada a ningún sitio.

```bash
pip install scikit-learn
python tools/try_your_data.py conversaciones.csv
```

Necesita un archivo CSV con tres columnas (`conversation`, `text`, `need`) y te dice cuántos clientes no tendrían que explicarse otra vez, cuántos errores habría y si la mejora es clara. Con unas 300 conversaciones hay una primera respuesta. Si no te ayuda, te lo dice, y [también nos interesa saberlo](https://github.com/manzanaresnietopablo-code/hunchcard/issues/new?template=results.md).

## ¿Sirve de algo?

**Primero un modelo barato, y el caro solo cuando hay duda.** El barato lee todos los mensajes. Cuando, con su lectura, Hunchcard tendría que preguntar o no estaría bastante seguro, ese mensaje lo lee Claude, y el barato aprende de ello. Son 50 conversaciones nuevas, que Claude leyó sin ver las soluciones cuando ya estaba todo decidido (`experiments/cheap_first.py`).

| Puntos / mensajes que tuvo que leer Claude | ABCD, 20 | MultiWOZ, 30 |
|---|---|---|
| Solo Claude | 0,93 / 100 % | 0,88 / 100 % |
| **Primero un clasificador entrenado** | **0,92 / 28 %** | **0,91 / 36 %** |
| **Primero SmolLM2**, un modelo de lenguaje de 98 MB sin entrenar | **0,93 / 25 %** | **0,93 / 55 %** |
| Solo el clasificador | 0,59 / 0 % | 0,28 / 0 % |
| Solo SmolLM2 | 0,38 / 0 % | −0,21 / 0 % |

- **Es el uso más claro que hemos encontrado, y se mantuvo con conversaciones nuevas.** Las cuatro diferencias con mandarlo todo a Claude quedaron entre −0,03 y +0,03 puntos, con márgenes de hasta 0,09.
- **Ahorra menos cuando la gente necesita varias cosas.** En MultiWOZ esperábamos menos del 35 % y del 50 %, y fue el 36 % y el 55 %.
- En las 90 conversaciones usadas para ajustarlo, la diferencia fue de −0,11 a +0,03, con entre el 21 % y el 60 % de los mensajes.
- Son pocas conversaciones, empieza desde cero y solo son simuladas las respuestas de los clientes. Con SmolLM2 no sabe cuánto se repite cada necesidad, así que los puntos de «solo Claude» cambian un poco: 0,91 y 0,97.

**Un modelo de lenguaje pequeño, solo.** SmolLM2 leyó 600 conversaciones de cada conjunto (`experiments/small_model.py`). Hacer lo que dice cuando está seguro al 50 % llevó a entre 97 y 119 decisiones equivocadas por cada 100 clientes. **Con Hunchcard, a 5 o 6.** Pero no hace milagros: resolvió todo en el 67 % de ABCD, el 49 % de MultiWOZ y el 99,6 % de Taskmaster-2, y los puntos se quedaron bajos (0,19, −0,17 y 0,58). Un modelo tan pequeño necesita a alguien detrás.

**Claude solo, o con Hunchcard.** Claude Opus 5.6 leyó 50 conversaciones reales sin ver las soluciones, dos veces: decidiendo él solo, y valorando los mensajes para que decidiera Hunchcard (`experiments/claude_alone.py`).

| | Todo resuelto | Mal por cada 100 | Preguntas | Puntos |
|---|---|---|---|---|
| **Claude solo** | 97,4 % | 0,6 | 0,12 | **0,92** |
| Con Hunchcard 0.9 | 97,5 % | 1,9 | 0,42 | 0,79 |
| **Con Hunchcard 0.10** | 97,9 % | 0,8 | 0,17 | **0,90** |

- **Hunchcard no mejoró a Claude.** Hasta la 0.9 lo empeoraba, porque preguntaba cosas que ya estaban claras. Lo vimos en 40 conversaciones, cambiamos lo que se le pide al modelo y lo comprobamos con estas 50 nuevas. Ahora la diferencia es de −0,01 ±0,02.
- Es una prueba pequeña, con el mismo modelo en los dos papeles, y ese modelo ayudó a escribir Hunchcard. Solo son simuladas las respuestas de los clientes.

**Un lector barato que se cree demasiado seguro.** Un clasificador que dice «no hay duda» antes de tiempo, con hasta 1.000 conversaciones en cinco órdenes al azar (`experiments/too_sure.py`).

| Decisiones equivocadas por cada 100 / puntos | ABCD | MultiWOZ | Taskmaster-2 |
|---|---|---|---|
| Hacer lo que dice | 102,7 / −2,10 | 44,4 / −0,37 | 110,9 / −2,33 |
| **Hunchcard, aprendiendo de las respuestas** | **4,1 / 0,46** | **3,2 / 0,57** | **3,6 / 0,56** |

- **Para esto sirve.** Aprende de las quejas a no creer al lector, y en su lugar pregunta: más o menos una vez por cliente.
- Si el lector solo se pasa un poco de seguro, hay poco o nada que ganar: con un nivel del 70 % en lugar del 30 %, hacer lo que dice logró de 0,61 a 0,72 puntos, y Hunchcard de 0,48 a 0,65.

**Conversaciones enteras.** 7.261 conversaciones con mensajes escritos por personas. La IA los oye uno a uno, y puede actuar o preguntar. Solo son simuladas las respuestas del cliente: dice la verdad, y una de cada 20 se entiende mal. Todas las IAs reciben las mismas lecturas de un clasificador sencillo, entienden las respuestas y se ajustan con conversaciones aparte. Puntos: 1 si se resuelve todo, −3 por decisión equivocada y −0,3 por pregunta (`experiments/whole_conversations.py`).

| Puntos por cliente | ABCD | SGD | MultiWOZ | Taskmaster-2 |
|---|---|---|---|---|
| Cada mensaje por separado | 0,33 | −0,23 | 0,47 | −0,11 |
| Sumar todos los mensajes | 0,15 | 0,25 | 0,35 | 0,64 |
| Hunchcard, tal como viene | 0,53 | 0,17 | 0,24 | 0,59 |
| **Hunchcard, aprendiendo de las respuestas** (tras 300) | **0,69** | **0,42** | **0,63** | **0,84** |
| **Hunchcard, ajustado** con conversaciones pasadas | **0,72** | **0,42** | **0,77** | **0,87** |

- **Fue el mejor en los cuatro conjuntos,** ajustado o después de aprender, y las diferencias con los rivales ajustados son claras (márgenes del 95 %). Los rivales no aprendían de las respuestas.
- **Aprende solo.** La respuesta a «¿es una devolución?» le dice si acertaba, y una queja también. Empezó entre 0,17 y 0,57 puntos y llegó a entre 0,42 y 0,84 después de 300 conversaciones. Si la mitad de sus errores no recibían ninguna queja, el resultado era el mismo.
- **Unas IAs pueden aprender de otras.** Una nueva que empezó con lo aprendido por otras tres, en otros negocios, lo hizo mejor en sus primeras 30 conversaciones en los cuatro conjuntos: 0,70 puntos frente a 0,51 en ABCD, 0,42 frente a 0,27 en SGD, 0,60 frente a 0,37 en MultiWOZ y 0,82 frente a 0,59 en Taskmaster-2. Salió igual de bien cuando una de las tres mentía. Todas usaban el mismo tipo de lector; con modelos distintos aún no lo sabemos.
- **Sin aprender ni ajustar pregunta demasiado:** de una a dos veces por cliente. Fuera de ABCD, eso lo dejó por detrás de algún rival ajustado.
- **Aún se le escapan necesidades cuando hay varias.** Después de aprender, resolvió todo en el 83 % de SGD y el 92 % de MultiWOZ. Era el 79 % y el 86 % antes de que aprendiera a preguntar, cuando la persona se despide, por una necesidad que solo se había insinuado. Eso cuesta más preguntas, así que los puntos no cambiaron. Mirar cada mensaje por separado resolvió más, el 85 % y el 95 %, pero con unas tres veces más decisiones equivocadas.
- **Por el camino encontramos un error nuestro.** Después de atender una necesidad tardaba demasiado en ver la siguiente. Lo arreglamos mirando solo la parte de desarrollo de los datos, y medimos una vez con el resto. A los rivales no les dedicamos tanta atención.
- **Lo que está claro va primero.** Una persona que probaba la demostración dijo «me gustaría hablar con el jefe» y le volvió a preguntar por las zapatillas, por culpa de los mensajes anteriores. Ahora tiene su propio lugar en la lectura. Estos datos no marcan esas peticiones, así que solo está probado en el examen y en la simulación.
- **Un millón de situaciones inventadas** buscan errores en las reglas: gente que no contesta a la pregunta, cambia de idea o calla cuando la IA se equivoca, y lectores de muy buenos a muy malos (`experiments/a_million.mjs`). La versión 0.7 ignoró una petición clara 299.359 veces y preguntó por algo ya atendido 296.437. Esta, ninguna. A cambio tomó algunas decisiones equivocadas más, 5,5 frente a 5,0 por cada 100. Sirve para comparar versiones, y no dice nada de personas reales.
- Una IA que actúa por su primera impresión, sin preguntar, tomó de 0,6 a 5,6 decisiones equivocadas por cliente.

**Un relevo.** Una IA lee la primera mitad de los mensajes de un cliente y otra lee la segunda. 3.000 conversaciones de [ABCD](https://github.com/asappresearch/abcd), siempre probadas con las que el lector no había visto (`experiments/handoff.py`).

| Lo que recibe la segunda IA | Resueltos sin volver a preguntar | Mal, de esos |
|---|---|---|
| Nada | 11 % | 3,7 % |
| La suposición de la primera, como un hecho | 100 % | 9,2 % |
| **Una Hunchcard** | **69 %** | **2,3 %** |
| Todo lo que escribió el cliente | 82 % | 1,1 % |

En un solo relevo limpio como este, pasar unas probabilidades bien medidas daría lo mismo que una ficha. La ficha marca la diferencia cuando varias IAs repiten lo que han oído, como en la prueba siguiente.

**Atención al cliente.** 1.001 conversaciones entre dos personas, una de ellas en el papel de cliente con uno de diez problemas ([ABCD](https://github.com/asappresearch/abcd)). Las IAs solo actúan por su cuenta si están seguras al 93 % o más; si no, preguntan. Cada celda indica cuántos clientes se resolvieron sin preguntar y cuántos de esos estaban mal. Las reglas de Hunchcard se fijaron antes de esta prueba.

| | Seis IAs hablando | Pasa por cuatro IAs | Rebota entre ellas |
|---|---|---|---|
| **Recién instalado** | | | |
| Contar todas las opiniones | 97 %, 9,6 % mal | 76 %, 1,8 % mal | 91 %, 3,5 % mal |
| Media, media geométrica | 2 % a 5 %, 0 % mal | 1 % a 2 %, 0 % mal | 1 % a 2 %, 0 % mal |
| **Hunchcard** | **50 %, 0,8 % mal** | **62 %, 1,5 % mal** | **62 %, 1,5 % mal** |
| **Tras ajustar cada uno con 1.000 conversaciones pasadas** | | | |
| Contar todas las opiniones | 86 %, 5,8 % mal | 66 %, 1,7 % mal | 66 %, 1,7 % mal |
| Media geométrica | 65 %, 1,9 % mal | 68 %, 1,6 % mal | 68 %, 1,6 % mal |
| **Hunchcard** | **69 %, 1,6 % mal** | **74 %, 1,8 % mal** | **74 %, 1,8 % mal** |
| Una sola IA que lo lee todo | 84 %, 0,7 % mal | | |

- **Sin datos propios para ajustarlo, Hunchcard fue el único que funcionó en las tres situaciones.** Hacer la media casi nunca se atreve a actuar. Contar todas las opiniones va bien hasta que una IA habla dos veces.
- **Tras el ajuste, la ventaja es real pero moderada:** de 4 a 6 clientes más resueltos de cada 100 que con las medias, con errores parecidos (márgenes del 95 % de 2 a 3 puntos).
- **Lo que ahorra depende de lo que cuesta un error.** Si el listón para actuar sigue ese precio, un Hunchcard ajustado fue el más barato de los tres cuando un error costaba cinco preguntas o más, entre un 2 % y un 7 %. Recién instalado, contar todas las opiniones salió más barato si un error costaba menos de quince preguntas o más de veinte, porque una ficha nunca afirma más del 95 % (`experiments/costs.py`).
- **Bastan unas 100 conversaciones pasadas para ajustarlo.** Con ellas, `Trust.tune` resolvió el 70 % de media y los errores no pasaron del 2,2 % en ninguna muestra (`experiments/how_much_data.py`). Con 10 o 25, el resultado varía mucho.
- **Con otros datos, el resultado fue desigual.** Repetimos la prueba, sin cambiar nada, con 2.000 conversaciones habladas de [Taskmaster-2](https://github.com/google-research-datasets/Taskmaster). Recién instalado, Hunchcard resolvió el 88 % con un 0,1 % mal, mientras que las medias resolvieron del 2 % al 5 %. Tras el ajuste resolvió 4 puntos más que las medias, pero empató con contar todas las opiniones, en un 98 % (`experiments/replication.py`).
- **Casi nunca necesita preguntar.** Escuchando mientras el cliente habla, estuvo segura de lo que necesitaba en el 85 % de las conversaciones (2,5 % mal). Si puede actuar de una forma que sirva para las dos necesidades más probables, en el 95 % (1,5 % mal). Mira `experiments/without_asking.py`.
- **Si una sola IA puede leerlo todo, haz eso.** Costó más o menos la mitad. Hunchcard es para cuando no puede. La ficha compartida no llevaba correos, teléfonos, direcciones ni números de pedido, que aparecen en los mensajes del cliente hasta en un tercio de las conversaciones.
- **Con un modelo de lenguaje** que había leído las definiciones de la empresa, el relevo resolvió el 58 % de 40 clientes y el 4 % de esos estaba mal. Contar todas las opiniones resolvió el 70 % con un 4 % mal, así que con tan pocos casos no hay un ganador. Sin las definiciones, el 11 % estaba mal.
- Una ficha sin notas ocupa unos 2,7 kB, once veces más que el texto del cliente. Unir dos tarda 0,1 ms.

**Cuando el cliente cambia de tema.** Primero un restaurante y luego un taxi. Medimos cada mensaje a partir del segundo, en dos conjuntos donde la mayoría de clientes lo hace y en dos donde no lo hace nadie (`experiments/changing_needs.py`).

| Aciertos / falsa seguridad | Sumarlo todo (hasta la 0.5.2) | **Hunchcard 0.6** |
|---|---|---|
| Cambia el tema: [SGD](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue), 27.742 mensajes | 68,9 % / 17,8 % | **77,1 % / 4,4 %** |
| Cambia el tema: [MultiWOZ](https://github.com/budzianowski/multiwoz), 5.251 mensajes | 59,0 % / 26,0 % | **67,6 % / 11,4 %** |
| Una sola necesidad: ABCD, 1.001 conversaciones | 94,4 % / 1,1 % | 93,8 % / 0,8 % |
| Una sola necesidad: Taskmaster-2, 2.000 conversaciones | 98,9 % / 0,2 % | 98,4 % / 0,1 % |

- **Era otro error nuestro.** La ficha se quedaba en la primera necesidad, y muy segura.
- **Todavía tarda dos o tres mensajes en seguir el cambio.** En el primer mensaje tras él solo acierta entre el 23 % y el 31 %, igual que antes. Lo que mejora es lo que viene después y lo segura que está.
- Nuestra primera idea funcionó en SGD y falló en ABCD, donde perdía 14 puntos, así que la descartamos. La que se quedó se eligió con otros datos y después no se tocó. MultiWOZ y Taskmaster-2 solo se usaron para comprobarla.
- A los modelos de lenguaje [también les pasa](https://arxiv.org/abs/2609.32520).
- **Varias necesidades en una sola suposición no está resuelto.** `Talk` abre una para cada necesidad, y eso funciona mejor (arriba). Antes probamos una pregunta de sí o no por necesidad y no superó a una regla sencilla: apuntar toda necesidad que algún mensaje apoye con más de un 60 %. Esa regla logró 0,88 (F1) en SGD y 0,95 en MultiWOZ, pero inventa de 10 a 26 necesidades por cada 100 clientes (`experiments/several_needs.py`).

**Un límite para los errores.** `Trust.limit_mistakes` recibe conversaciones pasadas y los errores que aceptas, y responde cuánta seguridad hay que exigir (`experiments/error_limit.py`).

- **El límite se cumplió.** Sorteamos conversaciones pasadas 2.000 veces para cada caso. Se rompió como mucho en el 0,1 % de los sorteos, y admitíamos un 5 %. Elegir el listón a ojo rompió un límite del 2 % en cerca de la mitad.
- **Pide datos.** Con 1.000 conversaciones pasadas y un límite del 5 %, una IA podría resolver sola el 75 % de ABCD. Con 100 casi nunca puede prometer nada, y lo dice.
- **Solo vale si los clientes nuevos se parecen a los pasados.** Cuando solo llegaron las tres necesidades más difíciles, un límite del 3 % acabó en un 5 % de errores. Repite el cálculo cuando algo cambie.
- **Si tiene que preguntar, bastan dos opciones.** A mitad de conversación, si la IA no estaba segura, la necesidad correcta era una de las dos más probables el 97 % de las veces en ABCD y el 99 % en Taskmaster-2. `Claim.options` las da.

**Sentimientos, en muchos idiomas.** Seis IAs leen hasta dos mensajes de una persona cada una y después hablan por parejas durante cinco rondas. «Falsa seguridad» es acabar equivocada con más del 90 % de seguridad. Los rivales son IAs que repiten opiniones, contando cada repetición la cuarta parte que la primera vez (los modelos de lenguaje hacen [algo parecido](https://arxiv.org/abs/2610.06192)), y dos formas prudentes de hacer la media. Escribimos qué contaría como éxito antes de medir.

| | Repetir opiniones | Media | Media geométrica | **Hunchcard** |
|---|---|---|---|---|
| **25 idiomas**, 14.761 textos, clasificadores sencillos: aciertos | 66 % | 67 % | 67 % | **69 %** |
| Falsa seguridad | 19,6 % | 0,0 % | 0,1 % | **0,2 %** |
| **Inglés**, 1.568 personas, clasificadores sencillos: aciertos | 74 % | 74 % | 74 % | **76 %** |
| Falsa seguridad | 19,1 % | 0,1 % | 0,1 % | **0,5 %** |
| **Un modelo de lenguaje**, 120 personas, inglés y español: aciertos | 84 % | 81 % | 80 % | **81 %** |
| Falsa seguridad | 14,5 % | 0,1 % | 0,6 % | **2,7 %** |
| **Una de las seis miente** e inventa mensajes: falsa seguridad | sin probar | sin probar | 12,9 % | **2,0 %** |

Lo que sacamos de aquí:

- Hunchcard evita casi toda la falsa seguridad y acierta algo más que hacer la media, porque junta varias lecturas del mismo mensaje.
- **Con un modelo de lenguaje y tres mensajes por persona, hacer la media fue igual de bueno.** Las seis IAs compartían modelo, así que compartían sus errores.
- Con conversaciones más largas, Hunchcard se adelantó: con unos 7 mensajes y errores que cuestan el triple que un acierto, logró 0,94 puntos frente a 0,87 de la media geométrica. Esas conversaciones se hicieron juntando mensajes de personas distintas que sentían lo mismo, así que falta una prueba real.
- Cuando los mensajes dicen poco, preguntar siempre es casi tan bueno como cualquier otra cosa.

**Sentimientos que cambian mientras se habla.** Una IA lee una conversación frase a frase. Elegimos el ajuste con una parte de [MELD](https://github.com/declare-lab/MELD) (una serie de televisión), lo medimos una sola vez con otra parte y lo repetimos sin tocar nada con DailyDialog (diálogos escritos, tal como los publica [RECCON](https://github.com/declare-lab/RECCON)).

| Aciertos / falsa seguridad | MELD, 1.864 frases | DailyDialog, 1.955 frases |
|---|---|---|
| Solo el último mensaje | 58,7 % / 0,1 % | 62,6 % / 0,1 % |
| Sumarlo todo (Hunchcard hasta la 0.4) | 50,3 % / 7,3 % | 57,7 % / 7,8 % |
| **Lo anterior pierde peso (Hunchcard 0.5)** | **59,2 % / 0,3 %** | **63,9 % / 0,2 %** |

- **Nuestra propia ficha lo hacía mal.** Sumarlo todo sirve para una necesidad, que no cambia, y no para un sentimiento. Con lo que necesita un cliente pasa al revés: 94 % de aciertos sumándolo todo y 36 % si pierde tanto peso. Por eso solo `emotion` se desvanece así.
- La mejora frente a mirar solo el último mensaje es pequeña. Lo importante es no sumar.
- **Aprender cómo suele sentirse cada persona no ayudó.** Lo probamos con seis personas y hasta 1.000 frases de cada una. Con pocas frases fue peor, seguramente porque un puñado de frases muestra un momento y no una costumbre (`experiments/usual_self.py`). No está en la librería.
- Son diálogos escritos o actuados, y los lectores son clasificadores sencillos. En 16 diálogos actuados de IEMOCAP el lector solo acertó el 22 %, muy poco para sacar grandes conclusiones, pero sumarlo todo llegó a un 39 % de falsa seguridad, frente al 2 % si lo anterior pierde peso (`experiments/changing_feelings.py`).

Lo que falta: compararlo con pasar un resumen escrito por un modelo de lenguaje, que es lo que hace la mayoría; conversaciones en directo, varios modelos de lenguaje distintos y personas que juzguen el resultado. El modelo de lenguaje fue Claude Opus 5.6, que valoró frases mezcladas sin ver las respuestas. Sus valoraciones están en `experiments/llm_readings.json`; puede que ya conociera estos textos públicos. Los textos son de [EmpatheticDialogues](https://github.com/facebookresearch/EmpatheticDialogues) y [BRIGHTER](https://brighter-dataset.github.io) y no se incluyen. Todo se puede repetir desde `experiments/`, donde también están los resultados completos.

## De qué no te protege

- **Una mentirosa entre tus propias IAs.** Si miente una IA que marcaste como conocida, todas la creen.
- **Una mentirosa con muchos nombres.** El límite es por IA, así que las IAs necesitan una identidad demostrada, como la autenticación de A2A.
- **Una mentirosa nueva todavía confunde.** Casi nunca crea falsa seguridad, pero baja los aciertos de las demás (46 % en lugar de 76 % cuando inventa mensajes). Tras 50 casos confirmados por personas, sus mentiras dejaron de funcionar.

## Cualquier idioma

Las fichas usan códigos neutros como `tired`, y `label("tired", "es")` da la palabra que ve la gente. Hay etiquetas en 12 idiomas, y cada prueba guarda el idioma del mensaje.

Así el formato funciona en todas partes, pero las suposiciones no son igual de buenas en todas: los modelos de lenguaje leen peor las emociones [en idiomas con menos datos](https://brighter-dataset.github.io). Las traducciones las hizo una IA y necesitan revisión de hablantes nativos.

## Trabajos relacionados

- [Epistemic Sybil Resistance](https://arxiv.org/abs/2609.01873) y [Copies or Sources?](https://arxiv.org/abs/2610.06192) estudian el mismo problema en modelos de lenguaje: muchos informes no son muchas pruebas. La idea es anterior a los dos, y en robótica y redes de sensores la llaman doble conteo. Hunchcard no reclama la idea. Es un formato abierto y pequeño que la aplica a lo que las IAs creen sobre las personas.
- [A2A-Psychology](https://github.com/safety-quotient-lab/a2a-psychology), [Emotion Engine](https://github.com/pioneerjeff-labs/emotion-engine), [affectus](https://github.com/n-yokomachi/affectus) y [agent-emotion-core](https://github.com/AieatAssam/agent-emotion-core) describen el estado de la **IA**. Hunchcard describe lo que las IAs creen sobre la **persona**, así que se pueden usar juntos.
- [Human Context Protocol](https://icml.cc/virtual/2026/poster/67175) propone un almacén de preferencias que pertenece a la persona. Trata lo que cada uno decide contar de sí mismo; Hunchcard trata lo que las IAs suponen.
- [agent-handoff](https://github.com/dabit3/agent-handoff), [chain-thread](https://github.com/eugene001dayne/chain-thread) y [handoff-provenance](https://github.com/MarnieJ75/handoff-provenance) empaquetan y comprueban lo que una IA pasa a otra. Hunchcard cubre una parte de eso: cuánta seguridad hay sobre la persona. Puede viajar dentro de ellos.
- [What Survives Preregistered Testing in Multi-Agent Handoffs?](https://arxiv.org/abs/2612.04274) merece una lectura antes de repartir trabajo entre IAs. En más de 8.000 flujos de trabajo, una sola IA con todo el encargo fue el diseño más barato con todos los modelos, y ninguna forma de relevo ganó de manera constante.
- [EmotionML](https://www.w3.org/TR/emotionml/) es el formato del W3C para anotar emociones.

## No lo uses para

- puntuar, clasificar o vigilar a personas;
- deducir emociones en el trabajo o en la enseñanza (la librería se niega, y la ley europea lo prohíbe con pocas excepciones);
- diagnosticar a nadie ni tomar decisiones sobre alguien sin que lo sepa.

La librería no puede comprobar que el permiso sea real. Quien la usa responde de eso y de cumplir la ley que le corresponda.

## Colaborar

Lee [CONTRIBUTING.md](CONTRIBUTING.md). Licencia [Apache 2.0](LICENSE). Se escribió con ayuda de Claude, una IA de Anthropic.
