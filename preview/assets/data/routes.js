/* Historia y patrimonio: themed walking routes. Each stop names a monument the app already has in that
   city (any of its names), so tapping it opens the full monument page. `walk` is how to get there from
   the previous stop; `at` is [lat, lon]. Themes: unesco, romans, greeks, celts, vikings, medieval.
   Distance is worked out from the stops; scripts/audit-preview.mjs checks every route. */
window.ArchiSpotterRouteData = [
  {
    id: 'roma-antigua',
    themes: ['romans', 'unesco'],
    country: 'it',
    city: 'Roma',
    title: ['Roma antigua', 'Ancient Rome', 'Roma antica'],
    summary: [
      'Del Coliseo al Panteón, por el corazón del Imperio.',
      'From the Colosseum to the Pantheon, through the heart of the Empire.',
      'Dal Colosseo al Pantheon, nel cuore dell’Impero.'
    ],
    intro: [
      'Un recorrido a pie por los lugares donde Roma nació, gobernó y se divirtió: la colina de Rómulo, el foro de la República, los palacios de los emperadores, el gran circo de las carreras y el templo mejor conservado de la Antigüedad. Todo el centro histórico de Roma es Patrimonio de la Humanidad de la UNESCO.',
      'A walk through the places where Rome was born, ruled and enjoyed itself: Romulus’ hill, the Forum of the Republic, the emperors’ palaces, the great racing circus and the best-preserved temple of antiquity. The whole historic centre of Rome is a UNESCO World Heritage Site.',
      'Una passeggiata nei luoghi dove Roma nacque, governò e si divertì: il colle di Romolo, il Foro della Repubblica, i palazzi degli imperatori, il grande circo delle corse e il tempio meglio conservato dell’antichità. Tutto il centro storico di Roma è Patrimonio dell’Umanità UNESCO.'
    ],
    time: ['4 a 6 horas con visitas', '4 to 6 hours with visits', 'Da 4 a 6 ore con le visite'],
    tip: [
      'Una sola entrada sirve para el Coliseo, el Foro Romano y el Palatino: conviene reservarla en línea. El Panteón también requiere entrada. Llevá agua y calzado cómodo: hay subidas y piso de piedra.',
      'A single ticket covers the Colosseum, the Roman Forum and the Palatine: book it online. The Pantheon also needs a ticket. Bring water and comfortable shoes: there are slopes and stone paving.',
      'Un unico biglietto vale per Colosseo, Foro Romano e Palatino: conviene prenotarlo online. Anche il Pantheon richiede un biglietto. Porta acqua e scarpe comode: ci sono salite e pavimentazione in pietra.'
    ],
    stops: [
      {monument: 'Coliseo', at: [41.89021, 12.49223], walk: [
        'Empezá frente al Coliseo, a la salida de la estación de metro Colosseo (línea B).',
        'Start in front of the Colosseum, by the exit of Colosseo metro station (line B).',
        'Comincia davanti al Colosseo, all’uscita della stazione della metro Colosseo (linea B).']},
      {monument: 'Arco de Constantino', at: [41.8898, 12.4906], walk: [
        'Unos 2 minutos al suroeste del Coliseo, al comienzo de la Via di San Gregorio.',
        'About 2 minutes south-west of the Colosseum, where Via di San Gregorio begins.',
        'Circa 2 minuti a sud-ovest del Colosseo, all’inizio di via di San Gregorio.']},
      {monument: 'Foro Romano', at: [41.8925, 12.4853], walk: [
        'Unos 5 minutos. Entrá por la Via Sacra, pasando bajo el Arco de Tito, y bajá hacia el valle del Foro.',
        'About 5 minutes. Enter along the Via Sacra, passing under the Arch of Titus, and walk down into the Forum valley.',
        'Circa 5 minuti. Entra dalla Via Sacra, passando sotto l’Arco di Tito, e scendi nella valle del Foro.']},
      {monument: 'Monte Palatino', at: [41.8893, 12.4875], walk: [
        'Unos 10 minutos de subida desde el Foro, por las escaleras de los jardines Farnese.',
        'About a 10-minute climb from the Forum, up the steps of the Farnese Gardens.',
        'Circa 10 minuti di salita dal Foro, per le scale degli Orti Farnesiani.']},
      {monument: 'Circo Máximo', at: [41.8861, 12.4851], walk: [
        'Asomate primero a la terraza del palacio de Domiciano para verlo desde arriba. Después salí por Via di San Gregorio y bordeá la colina: unos 15 minutos.',
        'First look out from the terrace of Domitian’s palace to see it from above. Then leave by Via di San Gregorio and walk round the hill: about 15 minutes.',
        'Affacciati prima dalla terrazza del palazzo di Domiziano per vederlo dall’alto. Poi esci da via di San Gregorio e costeggia il colle: circa 15 minuti.']},
      {monument: 'Teatro de Marcelo', at: [41.8919, 12.4797], walk: [
        'Unos 15 minutos por Via dei Cerchi y Via della Greca. En el camino pasás por Santa María in Cosmedin y la Boca de la Verdad.',
        'About 15 minutes along Via dei Cerchi and Via della Greca. On the way you pass Santa Maria in Cosmedin and the Mouth of Truth.',
        'Circa 15 minuti per via dei Cerchi e via della Greca. Lungo la strada passi davanti a Santa Maria in Cosmedin e alla Bocca della Verità.']},
      {monument: 'Panteón de Agripa', at: [41.8986, 12.4769], walk: [
        'Unos 15 minutos por el antiguo Gueto judío y Largo di Torre Argentina, la plaza de templos republicanos donde fue asesinado Julio César.',
        'About 15 minutes through the old Jewish Ghetto and Largo di Torre Argentina, the square of Republican temples where Julius Caesar was murdered.',
        'Circa 15 minuti attraverso l’antico Ghetto ebraico e Largo di Torre Argentina, la piazza dei templi repubblicani dove fu ucciso Giulio Cesare.']}
    ]
  }
];
