<img src="icons/logo.png" alt="Nexus SG Ready" width="420">

# Nexus SG Ready

Lo Smart Grid della pompa di calore comandato dall'esubero fotovoltaico, in Home Assistant.
Colleghi i due contatti SG-Ready (i relè che hai già in Home Assistant), lo scambio con la
rete e qualche lettura della pompa. L'integrazione chiude e apre i contatti **nell'ordine
sicuro**, e decide sull'esubero **al lordo della pompa**.

Non parla con la pompa di calore e non dipende dalla marca. È stata scritta e provata per una
Mitsubishi **Ecodan**, ma funziona con qualunque macchina che abbia gli ingressi SG-Ready a
quattro stati.

## Perché al lordo della pompa

Una logica che guarda solo l'immissione in rete si spegne da sola. La pompa parte, si mangia
l'esubero, l'immissione sparisce e il contatto si apre. Poi la pompa si ferma, l'esubero torna
e il contatto si richiude, e così via.

Qui l'esubero è **immissione in rete più quello che la pompa sta assorbendo**. Quando la
pompa parte, questa grandezza non cambia: la decisione resta ferma.

La potenza della pompa si prende, nell'ordine:

1. da un **sensore di potenza**, se ne hai uno (pinza o contatore);
2. dalla **frequenza del compressore**, moltiplicata per i **W per Hz** (16 di default: 36 Hz =
   576 W);
3. dalla **potenza stimata**, fissa, mentre il compressore è acceso.

Serve almeno una fra potenza, compressore e frequenza: senza, il modulo non si salva. La
frequenza vale molto più della stima fissa: in riscaldamento la pompa gira spesso a 25–40 Hz e
assorbe 400–700 W, una stima pensata per l'ACS la conterebbe il doppio. Se hai solo il
compressore, abbassa la stima (i 1500 W di default valgono per l'ACS) e collega almeno la
produzione, che fa da tetto.

I 16 W/Hz vengono da una Ecodan, confrontando 131 fermate del compressore con il calo del consumo
della casa. Per un'altra macchina si fa lo stesso conto: quanto cala il consumo quando il
compressore si ferma, diviso gli Hz che aveva prima.

Se colleghi anche la **produzione fotovoltaica**, l'esubero lordo non la supera mai: la pompa non
può prendere più sole di quanto se ne produce. Il tetto corregge una stima troppo alta. Quando
interviene, l'attributo `esubero_limitato` è vero.

La pompa conta anche quando è partita da sola: così un ciclo ACS già in corso col sole si allunga
dei gradi dello SG.

Se compressore, potenza, frequenza o bollitore diventano illeggibili per poco (rete, riavvio del
gateway), per 10 minuti vale l'ultima lettura valida. Così non si crede la pompa ferma e non si
rilascia a metà ciclo. La produzione no: un tetto vecchio taglierebbe l'esubero di una nuvola già
passata.

## I contatti

| Contatto 1 | Contatto 2 | Stato della macchina (Ecodan) | Chi lo chiede |
|---|---|---|---|
| aperto | aperto | normale | stadio 0 |
| **chiuso** | aperto | accensione consigliata: ACS all'obiettivo + il delta impostato nella macchina | stadio 1 |
| **chiuso** | **chiuso** | comando di accensione: ACS al massimo del bollitore, anche con la resistenza | stadio 2, solo se abilitato |
| aperto | **chiuso** | **blocco**: niente riscaldamento, ACS e antilegionella | **mai** |

Il blocco non viene mai chiesto, e non ci si passa nemmeno per un attimo:

- **in salita** chiude il contatto 1, **aspetta** che Home Assistant lo veda chiuso, e solo dopo
  chiude il 2;
- **in discesa** apre il 2, aspetta la conferma, poi apre l'1;
- se un relè non conferma entro 30 secondi **si ferma lì** e segnala l'anomalia, invece di
  andare avanti alla cieca. Se è il 2 che non si apre, l'1 resta chiuso;
- una **sentinella** sorveglia i contatti in tutte le modalità. Se trova il solo contatto 2
  chiuso, lo riapre dopo 5 secondi, chiunque l'abbia chiuso (un'altra automazione, un tasto,
  un'app). Lo segnala con una notifica e con il sensore «Anomalia contatti». Se il relè non
  risponde, o se qualcosa continua a richiudere il contatto 2, riprova con attese che
  raddoppiano, fino a 10 minuti;
- comanda solo contatti che **legge**: dopo un riavvio aspetta che i relè compaiano e riparte
  dal loro stadio, invece di rilasciarlo;
- dalle opzioni **non si può togliere né cambiare un contatto chiuso**: l'integrazione
  ricaricata non lo vedrebbe più. E due voci non possono comandare gli stessi relè.

Consiglio per l'installatore: se puoi, rendi il blocco **fisicamente impossibile**. Fai passare
il contatto 2 da un secondo polo comandato dal contatto 1, per esempio con un relè ausiliario
bipolare.

## Come decide

- **Sale** di uno stadio quando l'esubero lordo resta sopra la soglia per tutto il **ritardo di
  attivazione**. Deve essere dentro la **fascia oraria** e passata la **pausa minima**
  dall'ultimo rilascio.
- **Controllo del bollitore** (acceso di default): se colleghi il bollitore, lo stadio 1 arriva
  solo con l'acqua **sotto la temperatura indicata**. Così ogni rabbocco è abbastanza grande da
  valere la partenza del compressore. **Spegnilo se lo SG alza anche il riscaldamento**: il
  bollitore è quasi sempre caldo, ma la casa il sole lo può prendere lo stesso.
- **Scende** quando l'esubero resta sotto la soglia meno l'**isteresi** per tutto il **ritardo di
  rilascio**, oppure subito fuori fascia. Mai prima della **durata minima**.
- **Tiene fino a fine ciclo ACS**: se il bollitore sta scaldando, lo stadio non si rilascia finché
  il compressore non si ferma, al massimo per la **tenuta massima**. Rilasciare a metà ciclo
  riporterebbe l'obiettivo al valore normale, e la macchina si fermerebbe con l'acqua già sopra.
  In riscaldamento il compressore gira per ore e il bollitore resta fermo: lì non si tiene, lo
  stadio segue l'esubero.
  - Il bollitore «sale» quando la media degli ultimi 3 minuti supera di almeno 1 °C la più bassa
    delle medie di 3 minuti dell'ultimo quarto d'ora. Così il sensore dell'Ecodan, che da fermo
    salta di un grado avanti e indietro per un minuto o due, non lo fa «salire»; e il calo che
    spesso c'è all'inizio del ciclo non fa da riferimento sbagliato.
  - La salita si vede qualche minuto dopo l'inizio del ciclo: sui cicli veri di una Ecodan da 4 a
    10 minuti, una volta 15 (bollitore freddo che prima cala). In quei minuti la tenuta non c'è
    ancora, e una nuvola già in corso può rilasciare lo stadio. Di solito non fa danni: un ciclo
    partito da solo ha l'acqua sotto l'obiettivo normale e lo finisce comunque, e uno partito per
    lo SG è quasi sempre coperto dalla durata minima.
  - Si guardano solo le letture vere, non quelle tenute per grazia. Quando non si sa se il
    bollitore sale (non è collegato, non si legge, oppure sono passati meno di 6 minuti da un
    riavvio o da un lungo buco nelle letture) si tiene per tutta la marcia del compressore, come
    nella 1.0.
- Uno scalino alla volta: da 0 a 2 si passa sempre per 1. La pausa minima vale anche prima di
  risalire da 1 a 2, così non si fa l'altalena fra i due stadi.
- Se lo scambio con la rete non si legge, non si sale, e si scende come senza esubero.

Il perché di ogni decisione è scritto nell'attributo `motivo` del sensore **Stadio richiesto**.
Per esempio: «Esubero 1350 W sopra 1000 W: stadio 1 fra 2 min».

## Modalità

Una select con tre modalità, che sopravvive ai riavvii:

| Modalità | Cosa fa |
|---|---|
| **Osservazione** | Decide e scrive il perché, ma **non tocca i contatti**. È quella di partenza, per confrontare le decisioni con il sistema che comanda i contatti oggi. |
| **Automatico** | Allinea i contatti alla decisione. Entrando in automatico non rilascia di colpo uno stadio che i contatti hanno già. Uscendo, riporta i contatti a normale, e riprova finché non ci arrivano, anche dopo un riavvio. |
| **Spento** | Non chiede nessuno stadio. Calcola ancora l'esubero. |

Se in automatico un altro sistema muove i contatti (una vecchia scena, un'automazione),
l'integrazione aspetta un minuto e li rimette, e ti avvisa con una notifica. Prima di passare
all'automatico **disattiva le altre logiche** che comandano gli stessi relè.

## Cosa nasce

| Entità | Cosa dice |
|---|---|
| **Modalità** (select) | automatico, osservazione, spento |
| **Stadio richiesto** | `normale`, `consigliato` o `comando`, con attributi `motivo`, `esubero_lordo`, `potenza_pdc`, `potenza_pdc_da` (`misura`, `frequenza`, `stima` o `ferma`), `esubero_limitato`, `pompa_in_marcia`, `bollitore_in_salita`, `tenuta`, `stato_contatti`, `ultimo_cambio`. Nel database finiscono solo quelli che cambiano di rado: `ultimo_cambio` conserva l'ora e il perché dell'ultimo cambio di stadio. |
| **Stadio dei contatti** | cosa vede la macchina dai contatti, chiunque li abbia mossi: anche `blocco` |
| **Esubero lordo** | W, immissione in rete più potenza della pompa; mai sopra la produzione, se è collegata |
| **Anomalia contatti** | diagnostico: blocco trovato o relè che non conferma, con il dettaglio |

## Installazione

1. In **HACS** — da Home Assistant 2026.11 si chiama **Marketplace**, in *Impostazioni* — cerca **Nexus SG Ready** e installala
2. **Riavvia Home Assistant**
3. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Nexus SG Ready**

> Per provare una versione non ancora pubblicata si può aggiungere questo repository a mano, come *repository personalizzato* di categoria **Integration**: `https://github.com/Pacco24626/nexus_sg_ready`

## Configurazione

Il modulo arriva già compilato. Le entità sono riconosciute dal nome. Convenzione del contatore
e produzione sono prese da Nexus Fotovoltaico, se legge lo stesso scambio. Tutto si cambia poi
da **Configura**.

| Sezione | Voci |
|---|---|
| Contatti SG | **contatto 1** (obbligatorio), contatto 2 (solo per lo stadio 2), correggi il blocco |
| Rete | **scambio con la rete** (obbligatorio, W o kW), convenzione del contatore, produzione fotovoltaica (W o kW) |
| Pompa di calore | potenza assorbita, compressore attivo, frequenza del compressore (**almeno una delle tre**), temperatura del bollitore, potenza stimata in marcia (1500 W), W per Hz (16), controllo del bollitore (sì), attiva solo con il bollitore sotto (48 °C) |
| Stadi | esubero per lo stadio 1 (1000 W), isteresi (300 W), abilita lo stadio 2 (no), esubero per lo stadio 2 (2500 W) |
| Tempi e fascia oraria | fascia 09:00–18:00, ritardo di attivazione 3 min, ritardo di rilascio 10 min, durata minima 10 min, pausa minima 10 min, tieni fino a fine ciclo (sì), tenuta massima 60 min |

Scambio, produzione e potenza della pompa devono essere **potenze** (W o kW): un contatore di
energia (kWh) non viene accettato.

Durata minima e pausa di 10 minuti seguono la specifica SG-Ready (BWP 1.1, §3.1).

Aggiornando dalla 1.0, frequenza e produzione non si aggiungono da sole: sceglile da
**Configura**. I campi nuovi partono dai valori di default, e il controllo del bollitore resta
acceso come prima. Una cosa cambia da sola: con il bollitore collegato, la tenuta vale solo
mentre l'acqua sale (vedi *Come decide*), quindi in riscaldamento lo stadio non si tiene più.

## Ecodan: da impostare sulla macchina

Nel menu di servizio, **Smart grid ready**: acqua calda **On** e il delta per l'accensione
consigliata, per esempio +5 °C. Di fabbrica è inattivo, e il contatto 1 da solo non fa niente.

Il **riscaldamento** si può accendere se la macchina lascia impostare la mandata degli stati SG,
per esempio 32 °C per l'accensione consigliata e 35 °C per il comando: col sole la casa si
scalda qualche grado in più. In quel caso spegni il **controllo del bollitore** e collega la
**frequenza del compressore**. La temperatura del bollitore lasciala collegata: è quella che
distingue un ciclo ACS (si tiene fino alla fine) dal riscaldamento (no). Senza, lo stadio si
terrebbe per tutta la marcia del compressore, fino alla tenuta massima. Se invece negli stati SG la zona 1 va a mandate da 50–60 °C,
lascia il riscaldamento **Off**, a meno di avere un accumulo.

## Licenza

Apache 2.0.
