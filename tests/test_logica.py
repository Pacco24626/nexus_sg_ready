"""Prove a tavolino della logica: proposte, parametri, contatti e decisione.

    python tests/test_logica.py
"""

from __future__ import annotations

import math

import finto_ha  # noqa: F401  (prepara i moduli finti di Home Assistant)
from finto_ha import Banco

from nexus_sg_ready.logica import (
    PREDEFINITI,
    Decisore,
    Ingressi,
    errori_modulo,
    immissione,
    in_fascia,
    orario,
    parametri_da_modulo,
    proposte,
    stato_contatti,
    watt,
)

b = Banco("LOGICA")

# Le entita' vere di casa (19/09/2026), piu' qualche esca.
CASA = [
    "switch.cantina_sg_canale_1_430",
    "switch.cantina_sg_canale_2_431",
    "switch.cantina_sg_canale_1_e_2_429",
    "switch.pompa_di_calore_boost_acs",
    "sensor.nexus_t_energy_monitor_potenza_scambio_rete",
    "sensor.nexus_t_energy_monitor_produzione_fotovoltaico",
    "sensor.consumi_casa_watt_159",
    "binary_sensor.pompa_di_calore_pdc_compressore_attivo",
    "sensor.pompa_di_calore_pdc_temp_accumulo_acs",
    "sensor.pompa_di_calore_pdc_temp_mandata",
    "sensor.pompa_di_calore_pdc_frequenza_compressore",
    "light.salotto",
]

# -----------------------------------------------------------------------------
b.sezione("1. Proposte dal nome")
p = proposte(CASA)
b.v("contatto 1: il canale 1 vero", p.get("contatto_1") == "switch.cantina_sg_canale_1_430")
b.v("contatto 2: il canale 2 vero", p.get("contatto_2") == "switch.cantina_sg_canale_2_431")
b.v("il raggruppamento «canale 1 e 2» non viene proposto", "switch.cantina_sg_canale_1_e_2_429" not in p.values())
b.v("scambio: la potenza di scambio del Nexus-T, non i consumi dello Yubii",
    p.get("scambio_rete") == "sensor.nexus_t_energy_monitor_potenza_scambio_rete")
b.v("compressore riconosciuto", p.get("compressore") == "binary_sensor.pompa_di_calore_pdc_compressore_attivo")
b.v("bollitore: l'accumulo ACS, non la mandata", p.get("temperatura_acs") == "sensor.pompa_di_calore_pdc_temp_accumulo_acs")
b.v("nessuna potenza della pompa inventata", "potenza_pdc" not in p)
b.v("le entita' escluse non vengono proposte",
    "contatto_1" not in proposte(CASA, escludi=["switch.cantina_sg_canale_1_430"]))
# Controllo di sanita' della regola sul numero: con un'espressione ingenua («1$»)
# il canale 2 (431, finisce per 1) verrebbe preso come contatto 1.
import re  # noqa: E402

b.v("sanita': un'espressione ingenua sbaglierebbe davvero",
    re.search(r"sg.*1(_\d+)?$", "cantina_sg_canale_2_431") is not None)

# -----------------------------------------------------------------------------
b.sezione("2. Parametri del modulo")
dati = {
    "stadi": {"soglia_1": 1200, "isteresi": "250", "stadio_2": True, "soglia_2": 3000},
    "tempi": {"ora_inizio": "10:30:00", "ora_fine": "7:05", "ritardo_attivazione": 99999},
    "contatti": {"correggi_blocco": "si'"},
}
par = parametri_da_modulo(dati)
b.v("numeri convertiti", par["soglia_1"] == 1200.0 and par["isteresi"] == 250.0)
b.v("orario del selettore ridotto a HH:MM", par["ora_inizio"] == "10:30" and par["ora_fine"] == "07:05")
b.v("valore oltre il massimo riportato al massimo", par["ritardo_attivazione"] == 120.0)
b.v("booleano non valido: resta il predefinito", par["correggi_blocco"] is True)
b.v("campi assenti: predefiniti", par["durata_minima"] == PREDEFINITI["durata_minima"])
base = {**PREDEFINITI, "soglia_1": 800.0}
b.v("campi assenti nelle opzioni: resta il valore gia' configurato",
    parametri_da_modulo({}, base)["soglia_1"] == 800.0)
b.v("orari non validi rifiutati", orario("25:00") is None and orario("ieri") is None and orario("9:5") is None)

ent = {"contatto_1": "switch.a", "scambio_rete": "sensor.s", "compressore": "binary_sensor.c"}
b.v("modulo valido: nessun errore", errori_modulo(ent, PREDEFINITI) == {})
b.v("manca il contatto 1", errori_modulo({"scambio_rete": "sensor.s"}, PREDEFINITI) == {"base": "mancano_obbligatorie"})
b.v("manca lo scambio", errori_modulo({"contatto_1": "switch.a"}, PREDEFINITI) == {"base": "mancano_obbligatorie"})
b.v("stessa entita' per due voci",
    errori_modulo({**ent, "contatto_2": "switch.a"}, PREDEFINITI) == {"base": "entita_ripetuta"})
b.v("stadio 2 senza contatto 2",
    errori_modulo(ent, {**PREDEFINITI, "stadio_2": True}) == {"base": "stadio_2_senza_contatto"})
b.v("soglie invertite",
    errori_modulo({**ent, "contatto_2": "switch.b"}, {**PREDEFINITI, "stadio_2": True, "soglia_2": 900})
    == {"base": "soglie_invertite"})
b.v("soglie invertite non contano con lo stadio 2 spento",
    errori_modulo(ent, {**PREDEFINITI, "soglia_2": 900}) == {})
b.v("fascia vuota", errori_modulo(ent, {**PREDEFINITI, "ora_fine": "09:00"}) == {"base": "fascia_vuota"})
b.v("senza compressore ne' potenza della pompa: errore (l'esubero sarebbe solo netto)",
    errori_modulo({"contatto_1": "switch.a", "scambio_rete": "sensor.s"}, PREDEFINITI) == {"base": "manca_pompa"})
b.v("basta la potenza della pompa, anche senza compressore",
    errori_modulo({"contatto_1": "switch.a", "scambio_rete": "sensor.s", "potenza_pdc": "sensor.p"}, PREDEFINITI) == {})

# -----------------------------------------------------------------------------
b.sezione("3. Letture")
b.v("kW convertiti in W", watt("1.5", "kW") == 1500.0)
b.v("W restano W", watt("-435", "W") == -435.0)
b.v("non disponibile: None", watt("unavailable", "W") is None)
b.v("immissione positiva: segno invariato", immissione(-435.0, "immissione_positiva") == -435.0)
b.v("prelievo positivo: segno invertito", immissione(-435.0, "prelievo_positivo") == 435.0)
b.v("contatti aperti: normale", stato_contatti("off", "off", True) == "normale")
b.v("solo 1: consigliato", stato_contatti("on", "off", True) == "consigliato")
b.v("1 e 2: comando", stato_contatti("on", "on", True) == "comando")
b.v("solo 2: blocco", stato_contatti("off", "on", True) == "blocco")
b.v("2 chiuso e 1 illeggibile: blocco (va corretto)", stato_contatti("unavailable", "on", True) == "blocco")
b.v("1 illeggibile e 2 aperto: non si sa", stato_contatti("unavailable", "off", True) is None)
b.v("senza contatto 2: solo normale o consigliato", stato_contatti("on", None, False) == "consigliato")
b.v("fascia di giorno", in_fascia(12 * 60, "09:00", "18:00") and not in_fascia(18 * 60, "09:00", "18:00"))
b.v("fascia a cavallo della mezzanotte", in_fascia(23 * 60, "22:00", "06:00") and in_fascia(60, "22:00", "06:00")
    and not in_fascia(12 * 60, "22:00", "06:00"))

# -----------------------------------------------------------------------------
# Decisione: il tempo in minuti, l'ora del giorno in «HH:MM».
MEZZOGIORNO = 12 * 60


def giro(d: Decisore, minuto: float, imm: float | None, *, comp: bool | None = None, acs: float | None = None,
         ora: int | None = None, pot: float | None = None):
    return d.valuta(Ingressi(immissione=imm, potenza_pdc=pot, compressore=comp, acs=acs,
                             minuti=MEZZOGIORNO + int(minuto) if ora is None else ora, adesso=minuto * 60))


def nuovo(**parametri) -> Decisore:
    return Decisore(parametri={**PREDEFINITI, **parametri})


b.sezione("4. Salita allo stadio 1")
d = nuovo()
r0 = giro(d, 0, 1200, comp=False)
r2 = giro(d, 2, 1200, comp=False)
r3 = giro(d, 3, 1200, comp=False)
b.v("sopra soglia ma prima del ritardo: resta 0", r0.stadio == 0 and r2.stadio == 0)
b.v("il motivo dice quanto manca", "fra 1 min" in r2.motivo)
b.v("dopo 3 minuti sopra soglia: stadio 1", r3.stadio == 1)

d = nuovo()
for m, imm in ((0, 1200), (1, 1200), (2, 500), (3, 1200), (5, 1200)):
    r = giro(d, m, imm, comp=False)
b.v("una nuvola azzera il ritardo: al minuto 5 non ancora", r.stadio == 0)
b.v("... e sale 3 minuti dopo il ritorno del sole", giro(d, 6, 1200, comp=False).stadio == 1)

d = nuovo()
for m in range(0, 10):
    r = giro(d, m, 3000, comp=False, ora=8 * 60)
b.v("fuori fascia non si sale", r.stadio == 0 and "Fuori fascia" in r.motivo)

d = nuovo()
for m in range(0, 10):
    r = giro(d, m, 1500, comp=False, acs=49.0)
b.v("bollitore sopra 48 °C: niente rabbocco piccolo", r.stadio == 0 and "Bollitore" in r.motivo)
d = nuovo()
for m in range(0, 4):
    r = giro(d, m, 1500, comp=False, acs=47.0)
b.v("bollitore a 47 °C: si attiva", r.stadio == 1)

d = nuovo()
for m in range(0, 10):
    r = giro(d, m, None)
b.v("senza scambio non si sale", r.stadio == 0 and "non disponibile" in r.motivo)

# -----------------------------------------------------------------------------
b.sezione("5. L'anello di retroazione della vecchia logica")


def anello(decisore: Decisore) -> list[int]:
    """Esubero netto di 1200 W; al minuto 4 parte la pompa (1500 W) e l'immissione
    scende a -300 W. Ritorna lo stadio minuto per minuto."""
    stadi = []
    for m in range(0, 40):
        in_marcia = m >= 4
        stadi.append(giro(decisore, m, 1200 - (1500 if in_marcia else 0), comp=in_marcia).stadio)
    return stadi


lordo = anello(nuovo(tenuta_ciclo=False))
b.v("al lordo della pompa lo stadio resta 1 per tutti i 40 minuti", lordo[3:] == [1] * 37)
netto = anello(nuovo(tenuta_ciclo=False, potenza_stimata=100))
b.v("sanita': contando la pompa come fosse spenta (100 W) lo stadio cade", 0 in netto[3:])

# -----------------------------------------------------------------------------
b.sezione("6. Tenuta fino a fine ciclo")


def nuvola(decisore: Decisore, fine_ciclo: int, durata: int = 90) -> list[int]:
    """Stadio 1 raggiunto col sole; dal minuto 5 la pompa gira fino a fine_ciclo e
    arriva una nuvola: immissione -1500 W (esubero lordo 0)."""
    stadi = []
    for m in range(0, durata):
        marcia = 5 <= m < fine_ciclo
        imm = 1200 if m < 5 else (-1500 if marcia else 0)
        stadi.append(giro(decisore, m, imm, comp=marcia).stadio)
    return stadi


tenuta = nuvola(nuovo(), fine_ciclo=40)
b.v("con la tenuta resta 1 finche' la pompa gira", all(s == 1 for s in tenuta[3:40]))
b.v("appena la pompa si ferma rilascia (il ritardo era gia' passato)", tenuta[40] == 0)
senza = nuvola(nuovo(tenuta_ciclo=False), fine_ciclo=40)
b.v("sanita': senza tenuta rilascia a meta' ciclo", 0 in senza[5:40])
lunga = nuvola(nuovo(tenuta_massima=60), fine_ciclo=85, durata=90)
b.v("la tenuta massima (60 min) fa cadere lo stadio anche con la pompa accesa",
    lunga[64] == 1 and 0 in lunga[65:85])

# -----------------------------------------------------------------------------
b.sezione("7. Durata minima, ritardo di rilascio e pausa")
d = nuovo(durata_minima=20, tenuta_ciclo=False)
stadi = [giro(d, m, 1200 if m < 4 else 0, comp=False).stadio for m in range(0, 40)]
b.v("salita al minuto 3", stadi[3] == 1)
b.v("esubero sparito al minuto 4: il ritardo (10) scadrebbe al 14, ma la durata minima tiene fino al 23",
    stadi[22] == 1 and stadi[23] == 0)
d = nuovo(durata_minima=0, tenuta_ciclo=False)
stadi = [giro(d, m, 1200 if m < 4 else 0, comp=False).stadio for m in range(0, 30)]
b.v("senza durata minima decide il ritardo di rilascio: 10 minuti", stadi[13] == 1 and stadi[14] == 0)

d = nuovo(durata_minima=0, tenuta_ciclo=False)
stadi = [giro(d, m, 1200 if (m < 4 or m >= 15) else 0, comp=False).stadio for m in range(0, 40)]
rilascio = stadi.index(0, 4)
risalita = stadi.index(1, rilascio)
b.v("dopo il rilascio il sole torna subito, ma la pausa (10) + il ritardo (3) contano",
    risalita - rilascio >= 10)
d = nuovo(tenuta_ciclo=False)
stadi = [giro(d, m, 1200 if m < 4 else 800, comp=False).stadio for m in range(0, 40)]
b.v("isteresi: a 800 W (sopra 1000 - 300) lo stadio 1 resta", stadi[-1] == 1)
d = nuovo(tenuta_ciclo=False)
stadi = [giro(d, m, 1200 if m < 4 else 650, comp=False).stadio for m in range(0, 40)]
b.v("isteresi: a 650 W (sotto 700) si rilascia", stadi[-1] == 0)

# -----------------------------------------------------------------------------
b.sezione("8. Fascia oraria e scambio mancante")
d = nuovo(durata_minima=0)
for m in range(0, 5):
    giro(d, m, 1500, comp=False, ora=17 * 60 + 50 + m)
r = giro(d, 10, 1500, comp=False, ora=18 * 60)
b.v("alle 18 si rilascia subito", r.stadio == 0 and "Fuori fascia" in r.motivo)
d = nuovo(durata_minima=0)
for m in range(0, 5):
    giro(d, m, 1500, comp=m >= 4, ora=17 * 60 + 50 + m)
r = giro(d, 10, 1500, comp=True, ora=18 * 60)
b.v("ma se la pompa sta scaldando si tiene", r.stadio == 1 and "tengo" in r.motivo)

d = nuovo(durata_minima=0, tenuta_ciclo=False)
stadi = [giro(d, m, 1200 if m < 4 else None, comp=False).stadio for m in range(0, 20)]
b.v("scambio sparito: si rilascia dopo il ritardo, come senza esubero", stadi[13] == 1 and stadi[14] == 0)

# -----------------------------------------------------------------------------
b.sezione("9. Stadio 2")
d = nuovo(stadio_2=True, soglia_2=2500)
stadi = [giro(d, m, 3000, comp=False).stadio for m in range(0, 10)]
b.v("uno scalino alla volta: 1 al minuto 3, poi altri 3 minuti per il 2 (al 7)",
    stadi[2] == 0 and stadi[3] == 1 and stadi[6] == 1 and stadi[7] == 2)
d = nuovo(stadio_2=True, soglia_2=2500, ritardo_attivazione=0)
b.v("anche senza ritardo non si salta da 0 a 2", giro(d, 0, 5000).stadio == 1 and giro(d, 1, 5000).stadio == 2)
d = nuovo(stadio_2=True, soglia_2=2500, durata_minima=0, tenuta_ciclo=False)
stadi = [giro(d, m, 3000 if m < 10 else 2000, comp=False).stadio for m in range(0, 40)]
b.v("esubero a 2000 dal minuto 10 (sotto 2500-300): torna a 1 dopo il ritardo, al 20, e ci resta",
    stadi[9] == 2 and stadi[19] == 2 and stadi[20] == 1 and stadi[-1] == 1)
d = nuovo(stadio_2=True, soglia_2=2500)
for m in range(0, 7):
    giro(d, m, 3000)
d.parametri["stadio_2"] = False
r = giro(d, 7, 3000)
b.v("stadio 2 tolto dalle opzioni mentre e' attivo: subito a 1", r.stadio == 1)
d = nuovo()
stadi = [giro(d, m, 9000).stadio for m in range(0, 15)]
b.v("stadio 2 non abilitato: con qualunque esubero si resta a 1", max(stadi) == 1)

# -----------------------------------------------------------------------------
b.sezione("9b. Revisione: altalena fra stadio 1 e 2, timer vecchi")
# Dal 2 si scende a 1; il sole torna subito: senza pausa si risalirebbe dopo il
# solo ritardo (3 min), e con la resistenza che entra solo allo stadio 2 si
# andrebbe avanti e indietro.
d = nuovo(stadio_2=True, soglia_2=2500, durata_minima=0, tenuta_ciclo=False, ritardo_rilascio=0)
stadi = [giro(d, m, 3000 if (m < 10 or m >= 11) else 1500, comp=False).stadio for m in range(0, 30)]
sceso = stadi.index(1, stadi.index(2))
risalito = stadi.index(2, sceso)
b.v("dopo la discesa 2 -> 1 la risalita aspetta la pausa minima (10) piu' il ritardo (3)",
    risalito - sceso >= 10)

# Stadio 1 con stadio 2 abilitato: un'attesa di salita non deve lasciare vecchio
# il conto alla rovescia di discesa.
d = nuovo(stadio_2=True, soglia_2=2500, durata_minima=0, tenuta_ciclo=False)
profilo = {m: (1200 if m < 4 else 500 if m < 8 else 3000 if m < 10 else 500) for m in range(0, 30)}
stadi = [giro(d, m, profilo[m], comp=False).stadio for m in range(0, 30)]
b.v("esubero sceso di nuovo al minuto 10: il rilascio arriva 10 minuti dopo, non prima",
    stadi[3] == 1 and stadi[19] == 1 and stadi[20] == 0)

# Lo spento azzera i conti alla rovescia.
d = nuovo()
giro(d, 0, 1500)
giro(d, 1, 1500)
d.valuta(Ingressi(1500, None, False, None, MEZZOGIORNO + 2, 2 * 60), spento=True)
r = giro(d, 120, 1500)
b.v("dopo lo spento si riparte con il ritardo intero", r.stadio == 0 and "fra 3 min" in r.motivo)

b.sezione("10. Potenza della pompa")
d = nuovo()
r = giro(d, 0, -200, comp=True, pot=800)
b.v("con la misura si usa la misura (800), non la stima", r.potenza_pdc == 800 and r.esubero == 600)
r = giro(d, 1, -200, comp=True, pot=None)
b.v("misura non leggibile: si ripiega sulla stima", r.potenza_pdc == 1500 and r.esubero == 1300)
r = giro(d, 2, -200, comp=None, pot=900)
b.v("senza compressore, la potenza misurata dice se e' in marcia", r.in_marcia is True)
r = giro(d, 3, 400, comp=False)
b.v("compressore spento: nessuna potenza aggiunta", r.potenza_pdc == 0 and r.esubero == 400)

# -----------------------------------------------------------------------------
b.sezione("11. Riavvio e modalita' spento")
d = nuovo(tenuta_ciclo=False)
d.riprendi(1, 100 * 60)
stadi = [giro(d, 100 + m, 0, comp=False).stadio for m in range(0, 15)]
b.v("ripreso allo stadio 1: nessuna durata minima da ripagare, rilascio dopo il solo ritardo",
    stadi[0] == 1 and stadi[9] == 1 and stadi[10] == 0)
d = nuovo()
for m in range(0, 4):
    giro(d, m, 1500)
d.imposta(0, 4 * 60)
r = d.valuta(Ingressi(1500, None, False, None, MEZZOGIORNO, 5 * 60), spento=True)
b.v("spento: stadio 0 e le misure restano calcolate", r.stadio == 0 and r.esubero == 1500 and "spento" in r.motivo)


# =============================================================================
# 1.1.0: lo SG della macchina alza anche la mandata del riscaldamento.
# =============================================================================
def giro_f(d: Decisore, minuto: float, imm: float | None, *, comp: bool | None = None, hz: float | None = None,
           fv: float | None = None, acs: float | None = None, pot: float | None = None, ora: int | None = None):
    return d.valuta(Ingressi(immissione=imm, potenza_pdc=pot, compressore=comp, acs=acs,
                             minuti=MEZZOGIORNO + int(minuto) if ora is None else ora, adesso=minuto * 60,
                             frequenza=hz, produzione=fv))


b.sezione("12. Potenza dalla frequenza del compressore")
b.v("proposta: la frequenza del compressore", p.get("frequenza_compressore") == "sensor.pompa_di_calore_pdc_frequenza_compressore")
d = nuovo()
r = giro_f(d, 0, -200, comp=True, hz=36)
b.v("36 Hz per 16 W/Hz: 576 W, non i 1500 della stima",
    r.potenza_pdc == 576 and r.esubero == 376 and r.potenza_da == "frequenza")
r = giro_f(d, 1, -200, comp=True, hz=None)
b.v("frequenza non leggibile: si ripiega sulla stima", r.potenza_pdc == 1500 and r.potenza_da == "stima")
r = giro_f(d, 2, -200, comp=True, hz=36, pot=800)
b.v("la misura vince sulla frequenza", r.potenza_pdc == 800 and r.potenza_da == "misura")
r = giro_f(d, 3, 400, comp=False, hz=36)
b.v("compressore spento: zero, anche se la frequenza arriva in ritardo", r.potenza_pdc == 0 and r.potenza_da == "ferma")
r = giro_f(d, 4, -100, comp=None, hz=40)
b.v("senza compressore la frequenza dice che e' in marcia", r.in_marcia is True and r.potenza_pdc == 640)
r = giro_f(d, 5, 300, comp=None, hz=0)
b.v("... e a 0 Hz che e' ferma", r.in_marcia is False and r.potenza_pdc == 0)
b.v("la potenza per Hz si cambia dalle opzioni", giro_f(nuovo(potenza_per_hz=20), 0, 0, comp=True, hz=50).potenza_pdc == 1000)
b.v("la frequenza basta da sola a salvare il modulo",
    errori_modulo({"contatto_1": "switch.a", "scambio_rete": "sensor.s", "frequenza_compressore": "sensor.f"}, PREDEFINITI) == {})
b.v("predefiniti nuovi: 16 W/Hz e controllo del bollitore acceso (come la 1.0)",
    PREDEFINITI["potenza_per_hz"] == 16 and PREDEFINITI["controllo_acs"] is True)

# -----------------------------------------------------------------------------
b.sezione("13. Tetto della produzione")
b.v("proposta: la produzione del Nexus-T, non quella del giorno",
    p.get("produzione_fv") == "sensor.nexus_t_energy_monitor_produzione_fotovoltaico"
    and "produzione_fv" not in proposte(["sensor.inverter_produzione_fotovoltaico_giornaliera",
                                         "sensor.produzione_fv_oggi"]))


def mattino_in_prelievo(decisore: Decisore, **extra) -> list[int]:
    """Un mattino in prelievo: 453 W dalla rete, compressore acceso a 36 Hz, fotovoltaico 647 W."""
    return [giro_f(decisore, m, -453, comp=True, **extra).stadio for m in range(0, 15)]


b.v("sanita': con la sola stima da 1500 W lo stadio scatta (era il difetto)", 1 in mattino_in_prelievo(nuovo()))
b.v("con il tetto della produzione non scatta", 1 not in mattino_in_prelievo(nuovo(), fv=647))
b.v("con la frequenza non scatta", 1 not in mattino_in_prelievo(nuovo(), hz=36))
r = giro_f(nuovo(), 0, -453, comp=True, fv=647)
b.v("l'esubero e' riportato alla produzione, e lo dice", r.esubero == 647 and r.limitato is True)
r = giro_f(nuovo(), 0, 1200, comp=False, fv=1500)
b.v("sotto la produzione il tetto non tocca niente", r.esubero == 1200 and r.limitato is False)
r = giro_f(nuovo(), 0, 100, comp=True, fv=-20)
b.v("produzione negativa (inverter di notte): tetto a zero", r.esubero == 0 and r.limitato is True)
r = giro_f(nuovo(), 0, None, comp=True, fv=647)
b.v("senza scambio resta senza esubero, tetto o no", r.esubero is None and r.limitato is False)

# -----------------------------------------------------------------------------
b.sezione("14. Controllo del bollitore")
d = nuovo(controllo_acs=False)
stadi = [giro(d, m, 1500, comp=False, acs=50.5).stadio for m in range(0, 5)]
b.v("controllo spento: si attiva anche col bollitore a 50,5 °C", stadi[3] == 1)
d = nuovo()
stadi = [giro(d, m, 1500, comp=False, acs=50.5).stadio for m in range(0, 5)]
b.v("sanita': col controllo acceso a 50,5 °C no", max(stadi) == 0)

# -----------------------------------------------------------------------------
b.sezione("15. Tenuta solo mentre il bollitore sale")


def rumore(m: float) -> float:
    """Un bollitore fermo che legge a mezzi gradi: 53,5 con salti a 54,5."""
    return 54.5 if int(m) % 5 in (1, 2) else 53.5


def nuvola_in_marcia(decisore: Decisore, acs_di, durata: int = 70, passo: float = 0.25) -> list[int]:
    """Sole fino al minuto 5 (stadio 1 al 3), poi esubero lordo 500 W (sotto 700) con il
    compressore sempre acceso. Lo stadio per ogni minuto intero; un giro ogni 15 s."""
    stadi = []
    m = 0.0
    while m < durata:
        r = giro(decisore, m, 1200 if m < 5 else -1000, comp=True, acs=acs_di(m))
        if m == int(m):
            stadi.append(r.stadio)
        m += passo
    return stadi


# Bollitore a 54 °C: serve il controllo spento, come quando lo SG alza la mandata.
riscalda = nuvola_in_marcia(nuovo(controllo_acs=False), rumore)
b.v("riscaldamento (bollitore fermo, sensore che salta): si rilascia dopo il ritardo, al 15",
    riscalda[3] == 1 and riscalda[14] == 1 and riscalda[15] == 0)
vecchia = nuvola_in_marcia(nuovo(), lambda m: None)
b.v("sanita': senza bollitore vale la regola di prima, si tiene per la tenuta massima",
    all(s == 1 for s in vecchia[3:63]) and vecchia[64] == 0)


def acs_ciclo(m: float) -> float:
    """Ciclo ACS fino al minuto 40: 45 °C che salgono di 0,25 °C al minuto."""
    return 45 + 0.25 * min(m, 40)


d = nuovo()
stadi = []
for minuto in range(0, 60):
    for quarto in range(4):
        m = minuto + quarto / 4
        r = giro(d, m, 1200 if m < 5 else -1000, comp=m < 40, acs=acs_ciclo(m))
    stadi.append(r.stadio)
b.v("ciclo ACS: si tiene finche' il compressore gira", all(s == 1 for s in stadi[3:40]))
b.v("... e si rilascia quando si ferma", stadi[40] == 0)

# Due ore di riscaldamento col sole, poi un ciclo ACS e una nuvola: la tenuta
# massima si conta dall'inizio della salita, non dalla partenza del compressore.
d = nuovo()
stadi = []
for minuto in range(0, 200):
    for quarto in range(4):
        m = minuto + quarto / 4
        acs = 45.0 if m < 120 else 45 + 0.25 * (min(m, 170) - 120)
        r = giro(d, m, 1200 if m < 125 else -1000, comp=m < 170, acs=acs)
    stadi.append(r.stadio)
b.v("ACS dopo due ore di riscaldamento: la nuvola delle 125 non rilascia a meta' ciclo",
    all(s == 1 for s in stadi[125:170]))
b.v("... e a fine ciclo si rilascia", stadi[171] == 0)
d = nuovo()
stadi = []
for minuto in range(0, 200):
    for quarto in range(4):
        m = minuto + quarto / 4
        r = giro(d, m, 1200 if m < 125 else -1000, comp=m < 170, acs=None)
    stadi.append(r.stadio)
b.v("sanita': contando dalla partenza del compressore (la regola di prima) si rilasciava a meta' ciclo",
    0 in stadi[125:170])


def salite(serie) -> list[bool | None]:
    d = nuovo()
    return [d._bollitore_in_salita(t, i * 15.0) for i, t in enumerate(serie)]


def salite_dal_primo(serie) -> list[bool]:
    """Il confronto scartato: ultimi tre minuti contro i primi tre della finestra."""
    esiti = []
    for i in range(len(serie)):
        finestra = serie[max(0, i - 59): i + 1]
        esiti.append(len(finestra) >= 24 and sum(finestra[-12:]) / 12 - sum(finestra[:12]) / 12 >= 1.0)
    return esiti


fermo = salite([rumore(i / 4) for i in range(0, 240)])
b.v("bollitore fermo con i salti del sensore: mai «in salita» in un'ora", True not in fermo)
b.v("appena partiti non si sa dire (None) per 6 minuti", fermo[:24] == [None] * 24 and fermo[24] is False)
# Inizio di un ciclo vero: il bollitore scende di 3,5 °C, poi sale di 0,3 °C al minuto.
# Con medie di tre minuti e 1 °C di soglia servono due gruppi dopo il minimo: ~7,5 min.
tuffo = [47.0] * 24 + [47 - 0.5 * i for i in range(1, 8)] + [43.5 + 0.075 * i for i in range(1, 120)]
s = salite(tuffo)
minimo = 24 + 7
b.v("dopo un tuffo di 3,5 °C la salita si vede entro 8 minuti dal minimo",
    True in s[minimo:minimo + 32])
b.v("sanita': confrontando con l'inizio della finestra la si vedeva almeno 4 minuti dopo",
    salite_dal_primo(tuffo).index(True) >= s.index(True) + 16)
s = salite([50.0 + 0.25 * i / 4 for i in range(0, 120)])
b.v("una salita regolare di 0,25 °C al minuto si vede", s[-1] is True)
s = salite([50.0] * 40 + [None] * 10 + [50.0] * 40)
b.v("una lettura mancante non dice niente ma non svuota la storia", s[45] is None and s[60] is False)

# -----------------------------------------------------------------------------
b.sezione("16. Revisione della 1.1.0")
from nexus_sg_ready import logica  # noqa: E402

VERA_FV = "sensor.nexus_t_energy_monitor_produzione_fotovoltaico"
ESCHE_FV = [
    "sensor.energia_produzione_fotovoltaica", "sensor.produzione_fv_giorno", "sensor.produzione_fv_odierna",
    "sensor.produzione_fotovoltaica_mensile", "sensor.produzione_fotovoltaico_annuale",
    "sensor.produzione_solare_settimanale", "sensor.produzione_fotovoltaico_kwh", "sensor.produzione_fv_lifetime",
    "sensor.oggi_produzione_fotovoltaica", "sensor.produzione_fv_prevista", "sensor.totale_produzione_fv",
    "sensor.produzione_fv_ieri", "sensor.inverter_produzione_fotovoltaico_giornaliera", "sensor.produzione_fv_oggi",
    "sensor.produzione_fv_mese", "sensor.produzione_fotovoltaica_anno", "sensor.produzione_fv_domani",
    "sensor.produzione_fv_ora", "sensor.produzione_fv_oraria", "sensor.produzione_fv_cumulata",
    "sensor.produzione_fv_media", "sensor.produzione_fv_massima", "sensor.produzione_fv_picco",
    "sensor.pv_power_today", "sensor.daily_pv_power", "sensor.solar_power_forecast", "sensor.forecast_pv_power",
    "sensor.total_solar_power", "sensor.inverter_pv_power_max",
]
prese = [e for e in ESCHE_FV if proposte([e]).get("produzione_fv")]
b.v(f"produzione: niente energia, previsioni o statistiche, ovunque sia la parola {prese or ''}", prese == [])
b.v("produzione: quella vera del Nexus-T si', anche fra le esche (e con «energy» nel nome)",
    proposte(ESCHE_FV + [VERA_FV]).get("produzione_fv") == VERA_FV)
BUONE_FV = [
    "sensor.pv_power", "sensor.solar_potenza", "sensor.inverter_pv_power", "sensor.huawei_solar_power",
    "sensor.victron_system_dc_pv_power", "sensor.fronius_pv_power", "sensor.inverter_solar_potenza",
    "sensor.inverter_produzione_fotovoltaica_istantanea",
]
perse = [e for e in BUONE_FV if proposte([e]).get("produzione_fv") != e]
b.v(f"produzione: le potenze istantanee, anche col nome del dispositivo davanti {perse or ''}", perse == [])
KWH_FV = "sensor.inverter_produzione_fv"
b.v("sanita': un nome da potenza che in ordine alfabetico viene prima",
    proposte([VERA_FV, KWH_FV]).get("produzione_fv") == KWH_FV)
b.v("... se e' un contatore in kWh non viene proposto, qualunque nome abbia",
    proposte([VERA_FV, KWH_FV], energie=[KWH_FV]).get("produzione_fv") == VERA_FV)
b.v("... e nemmeno come scambio o potenza della pompa",
    "scambio_rete" not in proposte(["sensor.potenza_scambio_rete"], energie=["sensor.potenza_scambio_rete"])
    and "potenza_pdc" not in proposte(["sensor.pdc_potenza"], energie=["sensor.pdc_potenza"]))

VERA_HZ = "sensor.pompa_di_calore_pdc_frequenza_compressore"
ESCHE_HZ = [
    "sensor.climatizzatore_soggiorno_compressor_frequency", "sensor.condizionatore_camera_frequenza_compressore",
    "sensor.ecodan_frequenza_compressore_massima", "sensor.compressor_frequency_target",
    "sensor.compressor_hz_setpoint", "sensor.compressore_frequenza_minima", "sensor.max_compressor_frequency",
]
prese = [e for e in ESCHE_HZ if proposte([e]).get("frequenza_compressore")]
b.v(f"frequenza: niente climatizzatori, massime, minime o obiettivi {prese or ''}", prese == [])
b.v("frequenza: quella vera della pompa, anche fra le esche",
    proposte(ESCHE_HZ + [VERA_HZ]).get("frequenza_compressore") == VERA_HZ)
buone = ["sensor.ecodan_compressor_frequency", "sensor.ecodan_compressor_frequency_hz", "sensor.pdc_compressore_hz"]
b.v("frequenza: i nomi comuni restano riconosciuti",
    all(proposte([e]).get("frequenza_compressore") == e for e in buone))

b.v("un contatore di energia non e' una potenza: kWh, Wh e MWh danno None",
    watt("6.3", "kWh") is None and watt("6300", "Wh") is None and watt("1", "MWh") is None)
b.v("sanita': kW e W restano potenze", watt("6.3", "kW") == 6300 and watt("630", "W") == 630 and watt("630", None) == 630)


def gradino(minuti_alto: float, basso: float = 53.5) -> list[bool | None]:
    """Bollitore fermo il cui sensore sale di un gradino (1 °C) e ci resta per un po', a ripetizione."""
    periodo = minuti_alto * 2
    return salite([basso + 1.0 if (i / 4) % periodo >= minuti_alto else basso for i in range(0, 240)])


def serie_piu_lunga(esiti) -> int:
    piu_lunga = corrente = 0
    for e in esiti:
        corrente = corrente + 1 if e is True else 0
        piu_lunga = max(piu_lunga, corrente)
    return piu_lunga


# Il prezzo dell'«almeno 1 °C»: un gradino tenuto 4 minuti sembra una salita, per poco.
b.v("bollitore fermo col sensore 4 minuti sul gradino alto: «in salita» al massimo per 2 minuti di fila",
    0 < serie_piu_lunga(gradino(4)) <= 8)
basi = [round(30 + x / 10, 1) for x in range(400)]
diversi = [x for x in basi if gradino(4, x) != gradino(4)]
b.v(f"il risultato non dipende dai decimali in virgola mobile (31,1 <-> 32,1 come 53,5 <-> 54,5) {diversi[:5] or ''}",
    diversi == [])
b.v("sanita': senza arrotondare, con certi decimali la differenza fra due medie esce sotto 1 (31,1: 0,9999999999999964)",
    any(sum([x + 1.0] * 12) / 12 - sum([x] * 12) / 12 < 1.0 for x in basi))


def salita_a_scalini(velocita: float, fase: float) -> list[bool | None]:
    """Ciclo ACS lento letto da un sensore a gradini di 1 °C: 6 minuti fermo, poi 40 di salita."""
    return salite([math.floor(45 + fase + velocita * max(0.0, i / 4 - 6)) + 0.5 for i in range(0, 46 * 4)])


def cadute(esiti) -> int:
    """Quante volte torna False dopo il primo True."""
    if True not in esiti:
        return -1
    dopo = esiti[esiti.index(True):]
    return sum(1 for a, z in zip(dopo, dopo[1:]) if a is True and z is False)


fasi = [k / 20 for k in range(20)]
b.v("salita lenta (2 °C in 15 min) con sensore a gradini di 1 °C: una volta vista, non sparisce a meta' ciclo",
    all(cadute(salita_a_scalini(v, f)) == 0 for v in (2 / 15, 0.15, 0.2) for f in fasi))
logica.SALITA_ACS = 1.000001
b.v("sanita': con «piu' di 1 °C» la stessa salita spariva e tornava (e la tenuta cadeva)",
    any(cadute(salita_a_scalini(2 / 15, f)) > 0 for f in fasi))
logica.SALITA_ACS = 1.0

b.fine()
