# Ayudar a las personas: lo que dicen los estudios y lo que hace Hunchcard

[English](PEOPLE.md)

Trata de `pack("talk")`, para una IA a la que la gente le cuenta cosas de su vida, y de las partes de la librería que atienden a quien está harto o en riesgo. Lo ha escrito una IA a partir de estudios publicados. **Todavía no lo ha revisado ningún psicólogo ni se ha probado con personas en riesgo.** Si eres profesional y ves algo mal, [dínoslo](https://github.com/manzanaresnietopablo-code/hunchcard/issues).

| Lo que se sabe | Lo que hace Hunchcard |
|---|---|
| **No todo el mundo quiere lo mismo.** El apoyo funciona mejor si encaja con lo que se buscaba (Cutrona y Russell, 1990). Y cambia al hablar: cuanto más fuerte es la emoción, más se quiere consuelo y menos soluciones ([Pauw y otros, 2025](https://doi.org/10.1037/emo0001382)). | No lo adivina por la emoción. Pregunta qué quiere la persona: que la escuchen, un consejo, información, que haga algo, compartir algo bueno o dejar el tema. |
| **El consuelo alivia, pero por sí solo puede no bastar para recuperarse** (el mismo estudio). | Después de escuchar un rato, propone pensar en qué podría ayudar o con quién hablarlo. |
| **Una IA que escucha puede ocupar el sitio de las personas.** En un ensayo con 981 personas durante 28 días, quienes hablaron de lo personal con una IA pasaron a preferirla más para eso, y menos a las personas ([Shi y otros, 2026](https://arxiv.org/abs/2608.23196)). | No se ofrece como apoyo principal y anima a contar con gente de confianza. |
| **Los chatbots son amables, pero se les escapa el peligro.** Una revisión de 29 estudios vio que a menudo no preguntan, que lo hacen peor cuando la señal no es clara y que dan tarde los teléfonos de ayuda ([UC Davis Health, 2026](https://health.ucdavis.edu/news/headlines/the-promise-and-limitations-of-ai-chatbots-for-mental-health/2026/12)). | Ante una señal dudosa pregunta enseguida y de forma directa. Ante una clara, llama a una persona sin esperar. Si dicen que no, una señal clara posterior sigue contando. |
| **Si alguien no quiere pedir ayuda, los chatbots se rinden o se repiten.** De 8.818 respuestas que animaban a pedirla, solo el 2 % preguntó qué lo hacía difícil ([estudio de 17 chatbots, 2026](https://arxiv.org/abs/2610.21253)). | Tiene la indicación de preguntar qué lo hace difícil y volver a ello con suavidad. |
| **No forzar la ayuda, no prometer lo que no se puede dar y conectar con otros** ([OMS, primera ayuda psicológica](https://www.who.int/publications/i/item/9789241548205)). | Lo mismo, en las instrucciones. |

## ¿Es mejor escuchar primero o aconsejar?

Miramos [ESConv](https://github.com/thu-coai/Emotional-Support-Conversation): 1.300 conversaciones en las que alguien con un problema real puntuó de 1 a 5 las respuestas de una persona formada para ayudar.

- **«Un consejo temprano cae mal»: no se confirmó.** Al principio recibió notas parecidas a las demás respuestas.
- **«Cae peor si hay enfado o tristeza que si hay preocupación»: tampoco.**
- **Sentirse escuchado antes: una diferencia pequeña,** de 0,06 a 0,08 estrellas. Lo miramos después, así que es solo una pista.

Por eso no hay una regla de «escucha siempre primero». Es más seguro preguntar qué quiere la persona. Eran voluntarios pagados, en inglés, que ya buscaban ayuda, y es una correlación.

## Lo que no hace, a propósito

- **No diagnostica ni predice qué le pasará a nadie.** Dice qué parece querer ahora y con cuánta seguridad.
- **No guarda sentimientos.** Una suposición sobre una emoción se debilita con cada mensaje y caduca en una hora.
- **No es un sistema de seguridad.** Depende de que tu modelo se dé cuenta. Si te puede escribir gente en riesgo, añade tus propios controles, muestra siempre los teléfonos de su país (en España, 112 y 024) y haz que lo revisen profesionales antes de usarlo.
