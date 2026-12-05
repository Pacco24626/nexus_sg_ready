"""Prove a tavolino del config flow e del flusso delle opzioni.

    python tests/test_config_flow.py
"""

from __future__ import annotations

import asyncio
import json
import os

import finto_ha  # noqa: F401
from finto_ha import Banco, BooleanSelector, Entry, Hass, NumberSelector, SelectSelector, TimeSelector, section

from nexus_sg_ready.config_flow import NexusSgReadyConfigFlow, NexusSgReadyOptionsFlow
from nexus_sg_ready.logica import CAMPI, PREDEFINITI, SEZIONI, SLOT

b = Banco("CONFIG FLOW")

C1 = "switch.cantina_sg_canale_1_430"
C2 = "switch.cantina_sg_canale_2_431"
RETE = "sensor.nexus_t_energy_monitor_potenza_scambio_rete"
COMP = "binary_sensor.pompa_di_calore_pdc_compressore_attivo"
ACS = "sensor.pompa_di_calore_pdc_temp_accumulo_acs"


def hass_vero(segno_fv: str | None = "prelievo_positivo", scambio_fv: str = RETE):
    hass = Hass()
    for entity_id in (C1, C2, "switch.cantina_sg_canale_1_e_2_429", RETE, COMP, ACS, "light.salotto"):
        hass.stati.imposta(entity_id, "off")
    if segno_fv:
        hass.stati.imposta(
            "sensor.fotovoltaico_mappa_impianto",
            "5",
            {"ruolo": "mappa_fotovoltaico", "entita": {"scambio_rete": scambio_fv}, "opzioni": {"segno_rete": segno_fv}},
        )
    # Un'entita' della stessa integrazione: non va proposta.
    hass.stati.imposta("switch.vecchio_sg_canale_1", "off")
    hass.registro.aggiungi("switch.vecchio_sg_canale_1", "nexus_sg_ready")
    return hass


def campi(schema):
    return {str(k): (k, v) for k, v in schema.items()}


def voce(risultato, sezione, nome):
    _, sez = campi(risultato["schema"])[sezione]
    for chiave, selettore in sez.schema.items():
        if str(chiave) == nome:
            return chiave, selettore
    raise KeyError(nome)


def suggerito(risultato, sezione, nome):
    chiave, _ = voce(risultato, sezione, nome)
    return (chiave.description or {}).get("suggested_value")


def modulo_valido(**modifiche):
    dati = {
        "nome": "PdC cantina",
        "contatti": {"contatto_1": C1, "contatto_2": C2, "correggi_blocco": True},
        "rete": {"scambio_rete": RETE, "segno_rete": "immissione_positiva"},
        "pompa": {"compressore": COMP, "temperatura_acs": ACS, "potenza_stimata": 1400.0, "acs_massima": 47.5},
        "stadi": {"soglia_1": 900.0, "isteresi": 200.0, "stadio_2": False, "soglia_2": 2500.0},
        "tempi": {"ora_inizio": "10:00:00", "ora_fine": "17:30:00", "ritardo_attivazione": 2.0,
                  "ritardo_rilascio": 8.0, "durata_minima": 10.0, "pausa_minima": 10.0,
                  "tenuta_ciclo": True, "tenuta_massima": 60.0},
    }
    for sezione, valori in modifiche.items():
        dati[sezione] = {**dati[sezione], **valori}
    return dati


async def main():
    # -------------------------------------------------------------------------
    b.sezione("1. Apertura del modulo")
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_vero()
    r = await flusso.async_step_user()
    c = campi(r["schema"])
    b.v("modulo utente", r["type"] == "form" and r["step_id"] == "user")
    b.v("nome proposto «Smart Grid PdC»", c["nome"][0].default == "Smart Grid PdC")
    b.v("cinque sezioni nell'ordine", [k for k in c if k != "nome"] == list(SEZIONI)
        and all(isinstance(c[s][1], section) for s in SEZIONI))
    b.v("i tempi partono chiusi, le altre aperte",
        c["tempi"][1].options["collapsed"] and not c["contatti"][1].options["collapsed"])
    b.v("contatti proposti dal nome", suggerito(r, "contatti", "contatto_1") == C1
        and suggerito(r, "contatti", "contatto_2") == C2)
    b.v("un'entita' di questa integrazione non viene proposta", suggerito(r, "contatti", "contatto_1") != "switch.vecchio_sg_canale_1")
    b.v("scambio, compressore e bollitore proposti", suggerito(r, "rete", "scambio_rete") == RETE
        and suggerito(r, "pompa", "compressore") == COMP and suggerito(r, "pompa", "temperatura_acs") == ACS)
    b.v("potenza della pompa non proposta (non c'e')", suggerito(r, "pompa", "potenza_pdc") is None)
    b.v("contatto 1 obbligatorio, contatto 2 facoltativo",
        type(voce(r, "contatti", "contatto_1")[0]).__name__ == "Required"
        and type(voce(r, "contatti", "contatto_2")[0]).__name__ == "Optional")
    b.v("convenzione presa da Nexus Fotovoltaico (stesso scambio)", voce(r, "rete", "segno_rete")[0].default == "prelievo_positivo")
    b.v("soglia 1 predefinita 1000 W", voce(r, "stadi", "soglia_1")[0].default == 1000)
    b.v("stadio 2 spento di default", voce(r, "stadi", "stadio_2")[0].default is False)
    b.v("selettori giusti: numero, interruttore, orario, scelta",
        isinstance(voce(r, "stadi", "soglia_1")[1], NumberSelector)
        and isinstance(voce(r, "stadi", "stadio_2")[1], BooleanSelector)
        and isinstance(voce(r, "tempi", "ora_inizio")[1], TimeSelector)
        and isinstance(voce(r, "rete", "segno_rete")[1], SelectSelector))
    b.v("la soglia ha unita' e limiti", voce(r, "stadi", "soglia_1")[1].config.get("unit_of_measurement") == "W")
    b.v("ogni campo dei parametri compare nel modulo",
        all(any(str(k) == campo.chiave for k in c[campo.sezione][1].schema) for campo in CAMPI))
    b.v("ogni entita' compare nel modulo",
        all(any(str(k) == slot.chiave for k in c[slot.sezione][1].schema) for slot in SLOT))

    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_vero(scambio_fv="sensor.altro_scambio")
    r = await flusso.async_step_user()
    b.v("scambio diverso da quello del fotovoltaico: convenzione predefinita",
        voce(r, "rete", "segno_rete")[0].default == "immissione_positiva")

    # -------------------------------------------------------------------------
    b.sezione("2. Invio")
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_vero()
    r = await flusso.async_step_user(modulo_valido())
    b.v("voce creata con il nome scelto", r["type"] == "create_entry" and r["title"] == "PdC cantina")
    dati = r["data"]
    b.v("entita' salvate senza sezioni", dati["entita"] == {"contatto_1": C1, "contatto_2": C2, "scambio_rete": RETE,
                                                          "compressore": COMP, "temperatura_acs": ACS})
    b.v("parametri salvati nel tipo giusto", dati["parametri"]["soglia_1"] == 900.0
        and dati["parametri"]["ora_inizio"] == "10:00" and dati["parametri"]["ora_fine"] == "17:30"
        and dati["parametri"]["tenuta_ciclo"] is True)
    b.v("tutti i parametri presenti", set(dati["parametri"]) == set(PREDEFINITI))

    r = await flusso.async_step_user(modulo_valido(contatti={"contatto_1": ""}))
    b.v("senza contatto 1: errore", r["type"] == "form" and r["errors"] == {"base": "mancano_obbligatorie"})
    b.v("il modulo rimostrato conserva le scelte", suggerito(r, "rete", "scambio_rete") == RETE
        and voce(r, "stadi", "soglia_1")[0].default == 900.0)
    r = await flusso.async_step_user(modulo_valido(stadi={"stadio_2": True}, contatti={"contatto_2": ""}))
    b.v("stadio 2 senza contatto 2: errore", r["errors"] == {"base": "stadio_2_senza_contatto"})
    r = await flusso.async_step_user(modulo_valido(stadi={"stadio_2": True, "soglia_2": 800.0}))
    b.v("soglie invertite: errore", r["errors"] == {"base": "soglie_invertite"})
    r = await flusso.async_step_user(modulo_valido(tempi={"ora_fine": "10:00:00"}))
    b.v("fascia vuota: errore", r["errors"] == {"base": "fascia_vuota"})
    r = await flusso.async_step_user(modulo_valido(contatti={"contatto_2": C1}))
    b.v("stesso relè per i due contatti: errore", r["errors"] == {"base": "entita_ripetuta"})

    # -------------------------------------------------------------------------
    b.sezione("3. Opzioni")
    entry = Entry({"entita": {"contatto_1": C1, "scambio_rete": RETE},
                   "parametri": {**PREDEFINITI, "soglia_1": 1200.0}}, entry_id="sg1")
    opzioni = NexusSgReadyOptionsFlow()
    opzioni.config_entry = entry
    opzioni.hass = hass_vero()
    r = await opzioni.async_step_init()
    b.v("modulo delle opzioni", r["type"] == "form" and r["step_id"] == "init")
    b.v("niente campo nome nelle opzioni", "nome" not in campi(r["schema"]))
    b.v("precompilato con la configurazione attuale", suggerito(r, "contatti", "contatto_1") == C1
        and suggerito(r, "contatti", "contatto_2") is None and voce(r, "stadi", "soglia_1")[0].default == 1200.0)
    r = await opzioni.async_step_init(modulo_valido(stadi={"soglia_1": 1500.0}))
    b.v("opzioni salvate", r["type"] == "create_entry" and r["data"]["parametri"]["soglia_1"] == 1500.0
        and r["data"]["entita"]["contatto_2"] == C2)
    r = await opzioni.async_step_init({"contatti": {"contatto_1": C1}, "rete": {"scambio_rete": RETE},
                                       "pompa": {"compressore": COMP}})
    b.v("un invio parziale conserva i parametri gia' configurati",
        r["type"] == "create_entry" and r["data"]["parametri"]["soglia_1"] == 1200.0)

    # -------------------------------------------------------------------------
    b.sezione("3b. Revisione: contatti chiusi e contatti gia' usati")
    entry = Entry({"entita": {"contatto_1": C1, "contatto_2": C2, "scambio_rete": RETE, "compressore": COMP},
                   "parametri": dict(PREDEFINITI)}, entry_id="sg1")
    opzioni = NexusSgReadyOptionsFlow()
    opzioni.config_entry = entry
    opzioni.hass = hass_vero()
    opzioni.hass.stati.imposta(C2, "on")
    r = await opzioni.async_step_init(modulo_valido(contatti={"contatto_2": ""}))
    b.v("togliere il contatto 2 mentre e' chiuso: errore", r["errors"] == {"base": "contatto_chiuso"})
    r = await opzioni.async_step_init(modulo_valido(contatti={"contatto_2": "switch.cantina_sg_canale_1_e_2_429"}))
    b.v("cambiarlo mentre e' chiuso: errore", r["errors"] == {"base": "contatto_chiuso"})
    r = await opzioni.async_step_init(modulo_valido(stadi={"soglia_1": 1300.0}))
    b.v("lasciandolo com'e' si salva anche se e' chiuso", r["type"] == "create_entry")
    opzioni.hass.stati.imposta(C2, "off")
    r = await opzioni.async_step_init(modulo_valido(contatti={"contatto_2": ""}))
    b.v("aperto si puo' togliere", r["type"] == "create_entry")

    hass = hass_vero()
    hass.config_entries.voci.append(entry)
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass
    r = await flusso.async_step_user()
    b.v("seconda voce: i contatti gia' usati non vengono proposti",
        suggerito(r, "contatti", "contatto_1") is None and suggerito(r, "contatti", "contatto_2") is None)
    r = await flusso.async_step_user(modulo_valido())
    b.v("seconda voce sugli stessi contatti: errore", r["errors"] == {"base": "contatto_in_uso"})
    opzioni = NexusSgReadyOptionsFlow()
    opzioni.config_entry = entry
    opzioni.hass = hass
    r = await opzioni.async_step_init(modulo_valido(stadi={"soglia_1": 1100.0}))
    b.v("le opzioni della voce stessa non contano i suoi contatti come «in uso»", r["type"] == "create_entry")

    # -------------------------------------------------------------------------
    b.sezione("3c. Frequenza del compressore e produzione (1.1.0)")
    FREQ = "sensor.pompa_di_calore_pdc_frequenza_compressore"
    PROD = "sensor.nexus_t_energy_monitor_produzione_fotovoltaico"
    INV = "sensor.inverter_potenza_attiva"

    def hass_nuovo(produzione_fv: str | None = None, scambio_fv: str = RETE):
        hass = hass_vero(segno_fv=None)
        for entity_id in (FREQ, PROD, INV, "sensor.produzione_fv_oggi",
                          "sensor.inverter_produzione_fotovoltaico_giornaliera"):
            hass.stati.imposta(entity_id, "0")
        entita_fv = {"scambio_rete": scambio_fv}
        if produzione_fv:
            entita_fv["produzione"] = produzione_fv
        hass.stati.imposta("sensor.fotovoltaico_mappa_impianto", "5",
                           {"ruolo": "mappa_fotovoltaico", "entita": entita_fv, "opzioni": {"segno_rete": "prelievo_positivo"}})
        return hass

    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_nuovo()
    r = await flusso.async_step_user()
    b.v("frequenza del compressore proposta dal nome", suggerito(r, "pompa", "frequenza_compressore") == FREQ)
    b.v("produzione proposta dal nome, non i contatori del giorno", suggerito(r, "rete", "produzione_fv") == PROD)
    b.v("potenza per Hz 16 W/Hz di default, con l'unita'", voce(r, "pompa", "potenza_per_hz")[0].default == 16
        and voce(r, "pompa", "potenza_per_hz")[1].config.get("unit_of_measurement") == "W/Hz")
    b.v("controllo del bollitore acceso di default (come la 1.0.1)", voce(r, "pompa", "controllo_acs")[0].default is True
        and isinstance(voce(r, "pompa", "controllo_acs")[1], BooleanSelector))
    b.v("frequenza e produzione facoltative",
        type(voce(r, "pompa", "frequenza_compressore")[0]).__name__ == "Optional"
        and type(voce(r, "rete", "produzione_fv")[0]).__name__ == "Optional")

    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_nuovo(produzione_fv=INV)
    r = await flusso.async_step_user()
    b.v("la produzione di Nexus Fotovoltaico vince sul nome", suggerito(r, "rete", "produzione_fv") == INV)
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_nuovo(produzione_fv=INV, scambio_fv="sensor.altro_scambio")
    r = await flusso.async_step_user()
    b.v("Nexus Fotovoltaico su un altro scambio: si torna al nome", suggerito(r, "rete", "produzione_fv") == PROD)
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_nuovo(produzione_fv="sensor.sparito")
    r = await flusso.async_step_user()
    b.v("produzione della mappa che non esiste piu': si torna al nome", suggerito(r, "rete", "produzione_fv") == PROD)

    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass_nuovo()
    solo_hz = modulo_valido(rete={"produzione_fv": PROD},
                            pompa={"compressore": "", "frequenza_compressore": FREQ, "potenza_per_hz": 15.5,
                                   "controllo_acs": False})
    r = await flusso.async_step_user(solo_hz)
    b.v("basta la frequenza per sapere se la pompa gira", r["type"] == "create_entry")
    b.v("frequenza e produzione salvate fra le entita'", r["data"]["entita"].get("frequenza_compressore") == FREQ
        and r["data"]["entita"].get("produzione_fv") == PROD and "compressore" not in r["data"]["entita"])
    b.v("potenza per Hz e controllo del bollitore salvati", r["data"]["parametri"]["potenza_per_hz"] == 15.5
        and r["data"]["parametri"]["controllo_acs"] is False)
    r = await flusso.async_step_user(modulo_valido(pompa={"compressore": ""}))
    b.v("senza compressore, potenza e frequenza: errore", r["type"] == "form" and r["errors"] == {"base": "manca_pompa"})

    vecchi = {k: v for k, v in PREDEFINITI.items() if k not in ("potenza_per_hz", "controllo_acs")}
    entry = Entry({"entita": {"contatto_1": C1, "scambio_rete": RETE, "compressore": COMP, "temperatura_acs": ACS},
                   "parametri": {**vecchi, "soglia_1": 1100.0}}, entry_id="sg101")
    opzioni = NexusSgReadyOptionsFlow()
    opzioni.config_entry = entry
    opzioni.hass = hass_nuovo()
    r = await opzioni.async_step_init()
    b.v("voce della 1.0.1: le opzioni mostrano i nuovi campi coi valori di default",
        voce(r, "pompa", "potenza_per_hz")[0].default == 16 and voce(r, "pompa", "controllo_acs")[0].default is True
        and voce(r, "stadi", "soglia_1")[0].default == 1100.0)
    b.v("voce della 1.0.1: frequenza e produzione non si aggiungono da sole",
        suggerito(r, "pompa", "frequenza_compressore") is None and suggerito(r, "rete", "produzione_fv") is None)
    r = await opzioni.async_step_init({"contatti": {"contatto_1": C1}, "rete": {"scambio_rete": RETE},
                                       "pompa": {"compressore": COMP}})
    b.v("voce della 1.0.1 salvata senza toccare i nuovi campi: prende i default",
        r["type"] == "create_entry" and r["data"]["parametri"]["potenza_per_hz"] == 16
        and r["data"]["parametri"]["controllo_acs"] is True and r["data"]["parametri"]["soglia_1"] == 1100.0)
    r = await opzioni.async_step_init(modulo_valido(rete={"produzione_fv": PROD},
                                                    pompa={"frequenza_compressore": FREQ, "controllo_acs": False}))
    b.v("dalle opzioni si aggiungono frequenza e produzione",
        r["type"] == "create_entry" and r["data"]["entita"]["frequenza_compressore"] == FREQ
        and r["data"]["entita"]["produzione_fv"] == PROD and r["data"]["parametri"]["controllo_acs"] is False)

    KWH = "sensor.produzione_fv_cumulativa"
    hass = hass_nuovo()
    hass.stati.imposta(KWH, "6.3", {"unit_of_measurement": "kWh"})
    hass.stati.imposta(PROD, "647", {"unit_of_measurement": "W"})
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass
    r = await flusso.async_step_user(modulo_valido(rete={"produzione_fv": KWH}))
    b.v("contatore di energia scelto come produzione: errore", r["type"] == "form" and r["errors"] == {"base": "non_potenza"})
    r = await flusso.async_step_user(modulo_valido(pompa={"potenza_pdc": KWH}))
    b.v("... e come potenza della pompa: errore", r["errors"] == {"base": "non_potenza"})
    r = await flusso.async_step_user(modulo_valido(rete={"scambio_rete": KWH}))
    b.v("... e come scambio con la rete: errore", r["errors"] == {"base": "non_potenza"})

    # Un contatore in kWh col nome da potenza, primo in ordine alfabetico.
    CONTATORE = "sensor.inverter_produzione_fotovoltaico"
    hass2 = hass_nuovo()
    hass2.stati.imposta(CONTATORE, "6.3", {"unit_of_measurement": "kWh"})
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass2
    r = await flusso.async_step_user()
    b.v("la proposta salta un contatore in kWh anche col nome giusto", suggerito(r, "rete", "produzione_fv") == PROD)
    hass2.stati.imposta(CONTATORE, "630", {"unit_of_measurement": "W"})
    r = await flusso.async_step_user()
    b.v("sanita': lo stesso nome in W viene proposto (viene prima in ordine alfabetico)",
        suggerito(r, "rete", "produzione_fv") == CONTATORE)
    hass3 = hass_nuovo(produzione_fv=KWH)
    hass3.stati.imposta(KWH, "6.3", {"unit_of_measurement": "kWh"})
    flusso = NexusSgReadyConfigFlow()
    flusso.hass = hass3
    r = await flusso.async_step_user()
    b.v("nemmeno da Nexus Fotovoltaico si prende un contatore in kWh", suggerito(r, "rete", "produzione_fv") == PROD)
    r = await flusso.async_step_user(modulo_valido(rete={"produzione_fv": PROD}))
    b.v("sanita': la produzione in W si salva", r["type"] == "create_entry")
    opzioni = NexusSgReadyOptionsFlow()
    opzioni.config_entry = entry
    opzioni.hass = hass
    r = await opzioni.async_step_init(modulo_valido(rete={"produzione_fv": KWH}))
    b.v("anche dalle opzioni", r["type"] == "form" and r["errors"] == {"base": "non_potenza"})

    # -------------------------------------------------------------------------
    b.sezione("4. Traduzioni")
    cartella = os.path.join(os.path.dirname(__file__), "..", "custom_components", "nexus_sg_ready")
    testi = {}
    for nome in ("strings.json", os.path.join("translations", "it.json"), os.path.join("translations", "en.json")):
        with open(os.path.join(cartella, nome), encoding="utf-8") as f:
            testi[nome] = json.load(f)
    for nome, t in testi.items():
        sezioni = t["config"]["step"]["user"]["sections"]
        mancanti = [
            f"{s}.{v}" for s in SEZIONI
            for v in [slot.chiave for slot in SLOT if slot.sezione == s] + [c.chiave for c in CAMPI if c.sezione == s]
            if v not in sezioni[s]["data"]
        ]
        b.v(f"{nome}: ogni campo ha un'etichetta", mancanti == [])
        errori = {"mancano_obbligatorie", "entita_ripetuta", "stadio_2_senza_contatto", "soglie_invertite",
                  "fascia_vuota", "manca_pompa", "contatto_in_uso", "contatto_chiuso", "non_potenza"}
        b.v(f"{nome}: ogni errore ha un testo", set(t["config"]["error"]) >= errori)
        b.v(f"{nome}: anche nelle opzioni", set(t["options"]["error"]) >= errori)
        opz = t["options"]["step"]["init"]["sections"]
        b.v(f"{nome}: opzioni con le stesse sezioni", opz.keys() == sezioni.keys())
        diversi = [
            f"{s}.{parte}" for s in SEZIONI for parte in ("data", "data_description")
            if set((opz[s].get(parte) or {})) != set((sezioni[s].get(parte) or {}))
        ]
        b.v(f"{nome}: opzioni con le stesse etichette e descrizioni dei campi {diversi or ''}", diversi == [])
        nuovi = {"rete": ("produzione_fv",), "pompa": ("frequenza_compressore", "potenza_per_hz", "controllo_acs")}
        senza = [f"{s}.{v}" for s, voci in nuovi.items() for v in voci
                 if not (sezioni[s].get("data_description") or {}).get(v)]
        b.v(f"{nome}: i campi nuovi della 1.1.0 hanno la descrizione {senza or ''}", senza == [])
    b.v("strings.json e it.json coincidono", testi["strings.json"] == testi[os.path.join("translations", "it.json")])

    b.fine()


asyncio.run(main())
