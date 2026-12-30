# Hunchcard para empresas, en una página

**Qué hace.** Se coloca entre tu asistente de IA y tus clientes. Después de cada mensaje dice qué hacer: atender algo, preguntar entre dos opciones, seguir escuchando o llamar a una persona. No escribe las respuestas: eso lo sigue haciendo tu modelo.

**Es gratis y de código abierto** (Apache 2.0). Funciona en tus equipos y no envía nada a Hunchcard. Los mensajes solo van al modelo que tú elijas.

## Cuándo te sirve

| Tu caso | Lo que hemos medido |
|---|---|
| **Pagas un modelo caro para todos los mensajes** | Con un modelo barato delante, el caro leyó entre el 25 % y el 55 % de los mensajes, y el resultado fue casi el mismo (a 0,03 puntos o menos) en 50 conversaciones nuevas |
| **Usas un modelo barato y se equivoca** | Un lector que se creía demasiado seguro pasó de 44 a 111 decisiones equivocadas por cada 100 clientes a 3 o 4 |
| **Tu IA pasa clientes a personas** | Deja una nota con lo que se sabe y con cuánta seguridad, sin copiar lo que dijo el cliente |

**Cuándo no te sirve:** si un modelo potente ya lee toda la conversación y el precio te da igual, no decidirá mejor. Lo medimos: empató.

Estas pruebas usan conversaciones reales en inglés, con las respuestas a las preguntas simuladas. **Todavía no hay ninguna empresa que lo use ni pruebas con clientes en español.** Por eso el primer paso es probarlo en paralelo.

## Cómo empezar en una tarde

1. **Escribe tus motivos de contacto**, entre 5 y 12, con una frase que explique cada uno. O empieza con una lista hecha: `shop`, `clinic`, `hotel`, `telecom` o `software`.
2. **Arráncalo:**

   ```bash
   pip install hunchcard
   export AI_KEY=...
   hunchcard serve --needs shop --url https://tu-proveedor/v1 --model modelo-barato --expert-model modelo-caro --experience aprendido.json
   ```

3. **Envíale una copia de cada mensaje** a `POST /hear`, sin hacerle caso todavía.
4. **A la semana, compara** lo que habría hecho con lo que pasó. `GET /stats` te dice cuántos mensajes tuvo que leer el modelo caro, cuántas preguntas haría y cuántas veces un cliente dijo «no es eso».
5. **Si compensa, empieza por un solo motivo** de contacto, el más sencillo.

## Lo que hay que cuidar

- **Avisa al cliente** de que habla con una IA y deja siempre visible cómo llegar a una persona.
- **Marca lo que no debe decidir una IA:** `to_person` para quejas legales o dudas médicas, y `urgent` para emergencias.
- **No lo uses para puntuar ni vigilar a clientes o empleados.** Deducir emociones en el trabajo está prohibido en la Unión Europea, con pocas excepciones, y la librería se niega.
- **La protección de datos sigue siendo cosa tuya.** Hunchcard guarda poco, pero tu modelo lee los mensajes. Consúltalo con quien lleve estos temas.

¿Lo has probado? [Cuéntanos el resultado](https://github.com/manzanaresnietopablo-code/hunchcard/issues/new?template=results.md), también si es malo. No envíes conversaciones de clientes.
