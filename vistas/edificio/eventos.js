'use strict'
// Tabla editorial. Cada fila enlaza el evento original, el gag y el motivo.
// Los motivos explican las metáforas visuales y nunca se publican como hechos.
const eventArt=new Map([
  // Taller Arquitectura de los computadores
  ["4677d41696e4d8cbba0696f5", ["circuit", "Arquitectura de computadores, un chip sale despedido del circuito."]],
  // Taller de Liquid Galaxy y robótica con Gemini
  ["a6512926833d7a95f391d4d8", ["robot", "El taller menciona robótica y el prototipo se escapa."]],
  // Volatility clustering and modeling I
  ["ebbcfe72788940436ec67e70", ["ticker", "La gráfica de volatilidad atraviesa el borde del monitor."]],
  // AI Socratic Madrid x IE University - CGC
  ["7ce5c3f108714bb39b1fd2dc86369fcb", ["debate", "La conferencia socrática se convierte en un turno de preguntas."]],
  // Hackathon FP UP IV edición
  ["fpup2027valladolid", ["hack", "Hackatón de FP con portátiles, cables y pizza voladora."]],
  // Volatility clustering and modeling II
  ["ae41cbf300f30dac2e133fa0", ["wave", "La segunda parte de volatilidad oscila como una ola."]],
  // 3rd Winter School on AI for 6G Communications
  ["059a38bc3a13405ea29125c36e027db6", ["radio", "El taller de comunicaciones 6G anima una antena."]],
  // Bases de datos sin miedo y robots que razonan con Gemini
  ["331e82a94ef50d64f493dd97", ["robot", "El encuentro trata de bases de datos y robots que razonan."]],
  // Agentes de IA sin control: el riesgo invisible detrás de cada integración
  ["8e79e3d3d39d419b08906139", ["shield", "El riesgo de integrar agentes se representa con un escudo desbordado."]],
  // SEO local en temps d'IA
  ["6d69da52024bf8b35e732ffc", ["code", "SEO e IA en un editor donde se escapa un error."]],
  // IEEE Cybersec Spain: Seguridad en la era de la IA - Modo práctico - OWASP Madrid
  ["1027d42a91b24f08a6749165bd38c031", ["shield", "Una barrera protege el ordenador en la conferencia de ciberseguridad."]],
  // ETSIIdIA 2027 — ETSII dIA · Evento IA Sevilla
  ["c3e08f087e814a95ae9244002147e03d", ["idea", "Una bombilla cobra vida en las jornadas de IA."]],
  // Hackathon Economía Plateada Gijón 2027 – Memorial José Ángel García Tomás
  ["690df9fdb8c54dcd9af4c4b867473400", ["coffee", "Hackatón con mesa de programación y cafetera a presión."]],
  // WordPress 2030, el futuro de los profesionales de WordPress
  ["d1f99a5a3956d567015c4b9a", ["press", "WordPress y la edición de páginas provocan una lluvia de borradores."]],
  // La Càtedra AIMPLAS-UV convoca PlasticsGO!, el seu hackatón sobre sostenibilitat en el sector plàstic
  ["e151d55c469c4ed5808dd84bb4e5d362", ["printer", "Un extrusor de plástico convierte los descartes en un prototipo."]],
  // HackAsturIAs
  ["hackasturias2027oviedo", ["cloud", "Hackatón de IA con portátil y servidores en la nube."]],
  // Beyond Code Hackathon
  ["beyondcode2027fuenlabrada", ["code", "Beyond Code sitúa un error fuera del ordenador."]],
  // Markowitz (modern) portfolio theory I
  ["7186dfc1b2f1855a6c95c9b2", ["balance", "La primera parte de teoría de carteras equilibra pesos."]],
  // barcelonahackathon
  ["3e3429c1ad474dbca1f98e0a3912c60b", ["hack", "Hackatón con portátiles compartidos y cajas de pizza."]],
  // Markowitz (modern) portfolio theory II
  ["934af2a3bca9ccbd548fe75f", ["domino", "Las piezas de una cartera se afectan unas a otras."]],
  // VOLUNFAIR 2027
  ["9ebe6b015db4bfa85df1fa68", ["parcel", "La feria de voluntariado inspira una cadena de paquetes."]],
  // 5ª Jornada FP de Ciberseguridad Industrial e Infraestructuras Críticas - CiberFP 2027
  ["3b44c2acd45542c3bc7c2868af1b1a58", ["circuit", "Ciberseguridad industrial en un banco de electrónica."]],
  // HackUC3M ’27
  ["abe82705fabf47d6aa41f94da8c2d6bd", ["coffee", "Hackatón con ordenadores y café fuera de control."]],
  // Jornadas Internacionales Discursos medievales sobre la otredad cultural y religiosa en la Península Ibérica
  ["986872f4c7ec1608a90bacd4", ["book", "Un libro se abre solo en las jornadas de estudios medievales."]],
  // CAPM capital asset pricing model
  ["52f87e5881ac2156ee3c57d0", ["vault", "El taller de valoración de activos abre una caja fuerte."]],
  // Hackathon Humanización 2027
  ["49c19506d9f349b3abb815ef3a362db2", ["med", "El hackatón de humanización combina una pantalla y un corazón."]],
  // La guerra dels editors: quin és el millor per al teu projecte?
  ["7a16cb1ed32a0171512b8feb", ["debate", "Dos editores enfrentados toman la palabra por turnos."]],
  // HackUDC
  ["hackudc2027acoruna", ["hack", "HackUDC reúne portátiles, cables y una pizza en pleno vuelo."]],
  // ASTI Robotics Challenge
  ["77c15ceb01204514ba1ff741396bbefa", ["conveyor", "Competición de robótica en una cinta de pruebas."]],
  // Hackathon: resolviendo problemas reales de empresas
  ["urjchackathon2027marzo", ["idea", "Hackatón de retos empresariales con prototipo y bombilla."]],
  // Tech Venture Challenge
  ["e304b0c487684cd488f66eee53089302", ["rocket", "El reto de emprendimiento lanza un proyecto como un cohete."]],
  // Robolid 2027
  ["55f18a16252010c223e26a80", ["robot", "Un robot pierde el control en la competición de robótica."]],
  // XII JFET
  ["f8c6bc67eb77a608919e673a", ["talk", "Una ponencia con público para las jornadas JFET."]],
  // Extreme value theory I
  ["526ab271d0bda9db9aab241e", ["peak", "El máximo de una serie se convierte en una cima."]],
  // Extreme value theory II
  ["3d3a9e6c35f0ca1ed0199e7d", ["pendulum", "Un péndulo llega al extremo de su recorrido."]],
  // The Kelly criterion and its derivation
  ["c991c4637fb572eea8d9fd25", ["dice", "El criterio de Kelly inspira un juego de azar con dados."]],
  // Eurobot Spain Senior
  ["e323ee7429a32980b4317d5c", ["conveyor", "Eurobot lleva un prototipo al banco de pruebas."]],
  // HPE CDS Tech Challenge
  ["hpecds2027madrid", ["cloud", "El reto tecnológico enfrenta a un equipo con un servidor flotante."]],
  // Europa Cluniacensis. Poder, cultura y memoria
  ["82ada031b267b1ac620d3f6c", ["papers", "Historia y memoria en un archivo de documentos desordenados."]],
  // Black–Scholes I
  ["4d356abdd31fdd5977e5946f", ["pig", "Una hucha recoge monedas en el primer taller de valoración."]],
  // Hackathon: resolviendo problemas reales de empresas
  ["urjchackathon2027abril", ["printer", "El segundo reto empresarial fabrica un prototipo."]],
  // Black–Scholes II
  ["9009716c928ac606955870cd", ["bridge", "Una pasarela flexible representa el modelo en la segunda sesión."]],
  // Les eines d'IA que realment utilitzem cada dia
  ["10cbd652e26fa89380e2daf1", ["idea", "Las herramientas de IA encienden una idea en el taller."]],
  // Del prompt al bloc: desenvolupant blocs amb ¿Telex?
  ["bcbb7eaa4f7bbebae51a44e6", ["press", "La creación de bloques dispara páginas desde el editor."]],
  // Congreso Estatal de Estudiantes de Biociencias
  ["e61554a09bc13c7f14929a3c", ["dna", "El congreso de biociencias desata una doble hélice."]],
  // XXVIII Encuentro Nacional de Estudiantes de Matemáticas (ENEM)
  ["ed29aa861514dcba49765f07", ["pendulum", "El encuentro matemático explora una oscilación."]],
  // Captura a Bandeira
  ["capturaabandeirav2", ["flag", "La competición CTF convierte la bandera en el objetivo del juego."]],
  // Impacthon USC 2027
  ["impacthon2027", ["code", "El hackatón de la USC tiene un error de programación que atrapar."]],
])
