# Hunchcard

**Una forma común y prudente de que las IAs se digan lo que creen saber de una persona.**

[English](README.md) · [Otros idiomas](docs/languages) · [Especificación](SPEC.es.md) · Estado: 0.5, experimental

*Hunch* significa «corazonada» en inglés: una suposición a partir de pequeñas señales.

Cuando una IA lee «Da igual, ya lo hago yo», hace una suposición: ¿cansancio?, ¿enfado?, ¿prisa? Si la pasa como un hecho, la siguiente IA se la cree, y la que viene después ya está segura.

Una ficha Hunchcard lleva las **pruebas** en lugar de la conclusión:

- Quien la recibe recalcula lo que cree, así que repetir algo no lo hace más cierto.
- Lo que dice la persona gana a lo que cualquier IA ha deducido, si conoces a la IA que lo oyó.
- Una desconocida tiene un límite: una sola IA no puede convencer a las demás por su cuenta.
- No se comparte nada sin el acuerdo de la persona, y las suposiciones sobre emociones caducan en una hora salvo que se indique otra cosa.

No lee la mente ni hace que una IA sienta.

## Cuándo merece la pena

**Úsalo** cuando varias IAs ven partes distintas de lo que cuenta una persona y no pueden, o no deben, compartirlo todo: empresas distintas, datos privados o pases de una herramienta a otra.

**No lo necesitas** cuando una sola IA puede leer toda la conversación. Eso funciona mejor.

## Pruébalo

```bash
pip install https://github.com/manzanaresnietopablo-code/hunchcard/archive/refs/heads/main.zip
```

O, para ejecutar también los ejemplos:

```bash
git clone https://github.com/manzanaresnietopablo-code/hunchcard
cd hunchcard
pip install .
python examples/two_agents.py
```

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

La librería no depende de ninguna otra. Hay cuatro formas más de usarlo:

- **Cualquier modelo de lenguaje:** `read_message` convierte un mensaje, en cualquier idioma, en pruebas con el modelo que tú le des.
- **MCP:** ejecuta `pip install ".[mcp]"` y añade el comando `hunchcard-mcp` a tu asistente. Esta parte necesita Python 3.11; el resto funciona desde el 3.10.
- **LangGraph y otros:** mira la [guía de integración](docs/INTEGRATION.md), en inglés.
- **Otras IAs:** `hunchcard.a2a` transporta las fichas por el [protocolo Agent2Agent](https://a2a-protocol.org), y [js/hunchcard.js](js/hunchcard.js) tiene las reglas básicas en JavaScript.

## ¿Te serviría a ti?

Pruébalo con tus propias conversaciones, en tu ordenador. No se envía nada a ningún sitio.

```bash
pip install scikit-learn
python tools/try_your_data.py conversaciones.csv
```

Necesita un archivo CSV con tres columnas (`conversation`, `text`, `need`) y te dice cuántos clientes no tendrían que explicarse otra vez, cuántos errores habría y si la mejora es clara. Con unas 300 conversaciones hay una primera respuesta. Si no te ayuda, te lo dice, y [también nos interesa saberlo](https://github.com/manzanaresnietopablo-code/hunchcard/issues/new?template=results.md).

## ¿Sirve de algo?

**Un relevo.** Una IA lee la primera mitad de los mensajes de un cliente y otra lee la segunda. 3.000 conversaciones de [ABCD](https://github.com/asappresearch/abcd), siempre probadas con las que el lector no había visto (`experiments/handoff.py`).

| Lo que recibe la segunda IA | Resueltos sin volver a preguntar | Mal, de esos |
|---|---|---|
| Nada | 12 % | 4,5 % |
| La suposición de la primera, como un hecho | 100 % | 8,7 % |
| **Una Hunchcard** | **70 %** | **2,4 %** |
| Todo lo que escribió el cliente | 82 % | 1,1 % |

En un solo relevo limpio como este, pasar unas probabilidades bien medidas daría lo mismo que una ficha. La ficha marca la diferencia cuando varias IAs repiten lo que han oído, como en la prueba siguiente.

**Atención al cliente.** 1.001 conversaciones entre dos personas, una de ellas en el papel de cliente con uno de diez problemas ([ABCD](https://github.com/asappresearch/abcd)). Las IAs solo actúan por su cuenta si están seguras al 93 % o más; si no, preguntan. Cada celda indica cuántos clientes se resolvieron sin preguntar y cuántos de esos estaban mal. Las reglas de Hunchcard se fijaron antes de esta prueba.

| | Seis IAs hablando | Pasa por cuatro IAs | Rebota entre ellas |
|---|---|---|---|
| **Recién instalado** | | | |
| Contar todas las opiniones | 97 %, 9,5 % mal | 77 %, 1,8 % mal | 92 %, 3,4 % mal |
| Media, media geométrica | 2 % a 6 %, 0 % mal | 1 % a 2 %, 0 % mal | 1 % a 2 %, 0 % mal |
| **Hunchcard** | **51 %, 0,8 % mal** | **63 %, 1,6 % mal** | **63 %, 1,6 % mal** |
| **Tras ajustar cada uno con 1.000 conversaciones pasadas** | | | |
| Contar todas las opiniones | 86 %, 5,8 % mal | 67 %, 1,6 % mal | 67 %, 1,8 % mal |
| Media geométrica | 64 %, 1,6 % mal | 68 %, 1,6 % mal | 68 %, 1,6 % mal |
| **Hunchcard** | **70 %, 1,6 % mal** | **75 %, 1,7 % mal** | **75 %, 1,7 % mal** |
| Una sola IA que lo lee todo | 84 %, 0,7 % mal | | |

- **Sin datos propios para ajustarlo, Hunchcard fue el único que funcionó en las tres situaciones.** Hacer la media casi nunca se atreve a actuar. Contar todas las opiniones va bien hasta que una IA habla dos veces.
- **Tras el ajuste, la ventaja es real pero moderada:** de 6 a 8 clientes más resueltos de cada 100 que con las medias, con errores parecidos (márgenes del 95 % de 2 a 3 puntos).
- **Lo que ahorra depende de lo que cuesta un error.** Si el listón para actuar sigue ese precio, un Hunchcard ajustado fue el más barato de los tres cuando un error costaba cinco preguntas o más, entre un 1 % y un 13 %. Recién instalado, contar todas las opiniones salió más barato si un error costaba menos de quince preguntas o más de veinte, porque una ficha nunca afirma más del 95 % (`experiments/costs.py`).
- **Bastan unas 100 conversaciones pasadas para ajustarlo.** Con ellas, `Trust.tune` resolvió el 70 % de media y los errores no pasaron del 2,2 % en ninguna muestra (`experiments/how_much_data.py`). Con 10 o 25, el resultado varía mucho.
- **Con otros datos, el resultado fue desigual.** Repetimos la prueba, sin cambiar nada, con 2.000 conversaciones habladas de [Taskmaster-2](https://github.com/google-research-datasets/Taskmaster). Recién instalado, Hunchcard resolvió el 89 % con un 0,1 % mal, mientras que las medias resolvieron del 2 % al 6 %. Tras el ajuste resolvió 4 puntos más que las medias, pero empató con contar todas las opiniones, en un 98 % (`experiments/replication.py`).
- **Casi nunca necesita preguntar.** Escuchando mientras el cliente habla, estuvo segura de lo que necesitaba en el 79 % de las conversaciones (2,0 % mal). Si puede actuar de una forma que sirva para las dos necesidades más probables, en el 90 % (1,1 % mal). Mira `experiments/without_asking.py`.
- **Si una sola IA puede leerlo todo, haz eso.** Costó más o menos la mitad. Hunchcard es para cuando no puede. La ficha compartida no llevaba correos, teléfonos, direcciones ni números de pedido, que aparecen en los mensajes del cliente hasta en un tercio de las conversaciones.
- **Con un modelo de lenguaje** que había leído las definiciones de la empresa, el relevo resolvió el 60 % de 40 clientes y el 4 % de esos estaba mal. Contar todas las opiniones resolvió el 73 % con un 3 % mal, así que con tan pocos casos no hay un ganador. Sin las definiciones, el 11 % estaba mal.
- Una ficha sin notas ocupa unos 2,7 kB, once veces más que el texto del cliente. Unir dos tarda 0,1 ms.

**Sentimientos, en muchos idiomas.** Seis IAs leen hasta dos mensajes de una persona cada una y después hablan por parejas durante cinco rondas. «Falsa seguridad» es acabar equivocada con más del 90 % de seguridad. Los rivales son IAs que repiten opiniones, contando cada repetición la cuarta parte que la primera vez (los modelos de lenguaje hacen [algo parecido](https://arxiv.org/abs/2610.06192)), y dos formas prudentes de hacer la media. Escribimos qué contaría como éxito antes de medir.

| | Repetir opiniones | Media | Media geométrica | **Hunchcard** |
|---|---|---|---|---|
| **25 idiomas**, 14.761 textos, clasificadores sencillos: aciertos | 66 % | 67 % | 67 % | **69 %** |
| Falsa seguridad | 19,6 % | 0,0 % | 0,1 % | **0,2 %** |
| **Inglés**, 1.568 personas, clasificadores sencillos: aciertos | 74 % | 74 % | 74 % | **76 %** |
| Falsa seguridad | 19,1 % | 0,1 % | 0,1 % | **0,6 %** |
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

- **Nuestra propia ficha lo hacía mal.** Sumarlo todo sirve para una necesidad, que no cambia, y no para un sentimiento. Con lo que necesita un cliente pasa al revés: 94 % de aciertos sumándolo todo y 36 % si pierde peso. Por eso solo se desvanece `emotion`.
- La mejora frente a mirar solo el último mensaje es pequeña. Lo importante es no sumar.
- **Aprender cómo suele sentirse cada persona no ayudó.** Lo probamos con seis personas y hasta 1.000 frases de cada una. Con pocas frases fue peor, seguramente porque un puñado de frases muestra un momento y no una costumbre (`experiments/usual_self.py`). No está en la librería.
- Son diálogos escritos o actuados, y los lectores son clasificadores sencillos. En 16 diálogos actuados de IEMOCAP el lector solo acertó el 22 %, muy poco para sacar grandes conclusiones, pero sumarlo todo llegó a un 39 % de falsa seguridad, frente al 2 % si lo anterior pierde peso (`experiments/changing_feelings.py`).

Lo que falta: conversaciones en directo, varios modelos de lenguaje distintos y personas que juzguen el resultado. El modelo de lenguaje fue Claude Opus 5.6, que valoró frases mezcladas sin ver las respuestas. Sus valoraciones están en `experiments/llm_readings.json`; puede que ya conociera estos textos públicos. Los textos son de [EmpatheticDialogues](https://github.com/facebookresearch/EmpatheticDialogues) y [BRIGHTER](https://brighter-dataset.github.io) y no se incluyen. Todo se puede repetir desde `experiments/`, donde también están los resultados completos.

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
- [EmotionML](https://www.w3.org/TR/emotionml/) es el formato del W3C para anotar emociones.

## No lo uses para

- puntuar, clasificar o vigilar a personas;
- deducir emociones en el trabajo o en la enseñanza (la librería se niega, y la ley europea lo prohíbe con pocas excepciones);
- diagnosticar a nadie ni tomar decisiones sobre alguien sin que lo sepa.

La librería no puede comprobar que el permiso sea real. Quien la usa responde de eso y de cumplir la ley que le corresponda.

## Colaborar

Lee [CONTRIBUTING.md](CONTRIBUTING.md). Licencia [Apache 2.0](LICENSE). Se escribió con ayuda de Claude, una IA de Anthropic.
