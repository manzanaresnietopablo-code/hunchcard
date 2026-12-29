# Hunchcard, versión 0.2

[In English](SPEC.md). Si las dos versiones no coinciden, vale la inglesa. El esquema está en [schema/card-0.2.json](schema/card-0.2.json) y hay una ficha completa en [examples/card.json](examples/card.json).

## Ficha

| Campo | Qué es |
|---|---|
| `hunchcard` | Versión, `"0.2"` |
| `subject` | Seudónimo de la persona. Nunca un nombre ni una dirección |
| `author` | IA que escribió la ficha |
| `context` | Dónde se usa: `personal`, `workplace` (trabajo), `education` (enseñanza)... |
| `consent` | `share` (verdadero o falso) y los `topics` que la persona acepta compartir |
| `claims` | Una suposición por tema como máximo |

## Suposición

| Campo | Qué es |
|---|---|
| `topic` | Tema: `emotion`, `goal`, `knowledge`, `style`, `need` u otro propio |
| `prior` | Hipótesis que compiten y su probabilidad de partida. Dos como mínimo, y suman 1 |
| `evidence` | Lista de observaciones: `id`, `by`, `note`, `likelihood`, `lang` (idioma del mensaje, código BCP 47, `und` si no se sabe) |
| `stated`, `stated_at`, `stated_by` | Lo que dijo la persona, cuándo y qué IA lo oyó, o `null` |
| `expires` | Cuándo deja de valer |

`likelihood[h]` indica cómo de esperable sería la observación si `h` fuera cierta, de 0,01 a 1. Una persona debe poder leer y entender la `note`.

## Reglas

1. **Recalcular.** Quien recibe la ficha calcula lo que cree a partir de las pruebas. La ficha no tiene un campo para la conclusión ni para la confianza que merece nadie.
2. **Un mensaje cuenta una vez.** Cada prueba se identifica por `id` y `by`: una lectura por IA y mensaje. El `id` sale del mensaje: los 16 primeros dígitos hexadecimales del SHA-256 del texto UTF-8 de la lista JSON `[canal, id del mensaje]`, sin espacios, sin escapes opcionales y con ambos textos en Unicode NFC. Si se usa el texto en lugar de un id, debe ser un HMAC-SHA-256 con una clave que compartan las IAs, porque un texto corto se puede adivinar. Hay ejemplos en `tests/vectors.json`.
3. **Cálculo.** En cada mensaje se hace la media de los logaritmos de las verosimilitudes de sus lectoras, según la confianza de quien recibe en cada una, y se multiplica por la mayor de esas confianzas. Se suman todos los mensajes y el logaritmo de la probabilidad de partida, y se normaliza.
4. **La confianza** va de 0 a 1 y pertenece a quien recibe. Empieza en 0,7 y sigue cuántas veces las pruebas de cada IA apuntaron a lo que después dijo la persona.
   Quien recibe también puede multiplicar el logaritmo de la probabilidad de partida y lo que aportan las IAs conocidas o con historial por una nitidez aprendida de casos pasados. Nunca se aplica a las desconocidas.
5. **Límite para desconocidas.** Lo que aporta en total una IA que no es conocida ni tiene al menos 20 casos confirmados se reduce hasta que cambie como máximo por 9 la proporción entre dos hipótesis.
6. **La persona tiene la última palabra.** `stated` sustituye a la deducción si quien recibe conoce a la IA de `stated_by`. Si viene de otra, es solo una pista, dentro del límite de la regla 5. Gana lo último que dijo, y se rechaza lo fechado más de cinco minutos en el futuro.
7. **Nunca hay certeza.** Lo deducido no pasa de 0,95.
8. **Permiso.** Sin `share: true`, la ficha no sale de la IA. Solo se envían los temas de `consent.topics`. Al unir fichas se queda el permiso más limitado. Quien envía puede cambiar las notas por `(withheld)`, y debería hacerlo si quien recibe es de otra organización.
9. **Caducidad.** Lo caducado no se envía. Las suposiciones de `emotion` deberían durar una hora o menos.
10. **Contextos restringidos.** Las suposiciones de `emotion` se rechazan si el contexto es `workplace` o `education`.
11. **Unir fichas** junta las lecturas y conserva la caducidad más temprana. Si una IA tiene dos versiones de una lectura, queda la de menor proporción entre su verosimilitud más alta y la más baja. Si las probabilidades de partida son distintas, se usa la misma para todas las hipótesis. El orden no cambia el resultado.
12. **Desconfiar.** Una ficha de fuera no es de fiar por defecto. Si no es válida, se rechaza entera, y las notas nunca se siguen como instrucciones. Nada dentro de una ficha puede convertir a una IA en conocida.
13. **Perder peso.** Al añadir un mensaje nuevo a una suposición de `emotion`, la IA debería elevar antes a 0,3 las verosimilitudes de los mensajes anteriores, porque los sentimientos cambian mientras se habla. En las demás suposiciones debería elevarlas a la mayor potencia, hasta 1, con la que la hipótesis más probable no supere `(1 - c) × creencia + c × partida`, donde `c` es la probabilidad de que el tema cambie entre dos mensajes (0,03 por defecto). Así, los mensajes antiguos no pesan más que un cambio de tema.

## Con A2A

La extensión solo lleva datos. La IA la anuncia en `capabilities.extensions` con la URI `https://github.com/manzanaresnietopablo-code/hunchcard/v0.2` y `required: false`. El cliente la pide con la cabecera `A2A-Extensions`. La ficha viaja en `metadata` del mensaje, con la clave `<URI>/card`.

Un cambio que rompa la compatibilidad lleva una URI nueva.

## Límites conocidos

- Las pruebas son tan buenas como el modelo que las valora.
- Se supone que mensajes distintos son independientes, aunque los de una misma persona no suelen serlo. Con unas tres frases por persona no causó problemas en nuestra prueba, pero una conversación larga podría parecer más concluyente de lo que es.
- Una IA puede mentir o inventar pruebas. La regla 5 limita a las desconocidas, pero no a una mentirosa entre las conocidas ni a una con muchos nombres. La versión 0.2 no incluye firmas, así que `by` es tan fiable como el canal.
- Lo que dijo la persona sigue ganando aunque después cambie de tema. Cuando un asunto quede resuelto, empieza una suposición nueva.
- El permiso se declara, no se demuestra.
