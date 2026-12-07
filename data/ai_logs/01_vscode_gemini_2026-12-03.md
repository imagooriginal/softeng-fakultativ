kész a python script, ha válaszolt mind2 modell, hogy lehet h az egyik none-al válaszolt, a másik pedig egy sql lekérdezéssel?
Milyen felületen tudnám jól megjeleníteni az adatbázisomat, és így könnyen kérdéseket írni hozzá, ellenőrizni, hogy jó-e a lekérdezés amit írtak a modellek, és holtudnék utánajárni pontosan mennyibe kerülenk a tokenek ezeknél a szolgáltatóknál?

1. Hogyan lehet, hogy mindkét modell válaszolt, mégis az egyiknél SQL: None lett?

A src/app.py ezt írja ki:

python
print("SQL:", res["parsed"]["sql"] if res["parsed"] else None)

Ez két teljesen eltérő esetben is None-t eredményez — a Státusz: sor árulja el, melyik történt nálad:

Státusz: ok, de SQL: None (a modell szándékosan sql: null-t adott vissza)

A modell érvényes JSON-t küldött, de {"answerable": false, "sql": null, "reasoning": "..."} értékkel.

Gyakori okok ennél a kódban:

A prompts/text_to_sql.txt megadja a táblasémát, de nem sorolja fel, milyen categories.name értékek léteznek (Groceries, Dining, stb.), ezért egy óvatosabb modell elbizonytalanodhat.

Ha az 1. körben valamilyen validációs hiba történt, a 2. körös fallback üzenet (src/app.py) felkínálja a kiskaput („or set answerable=false and sql=null”), így javítás helyett inkább „feladja”.

Státusz: fallback_failed (res["parsed"] értéke None)

A modell válaszolt, de mindkét körben elbukott a validáción, és a call_and_validate() except ága (src/app.py) parsed: None-t adott vissza.

Tipikus kiváltó okok a jelenlegi implementációban:

Kettős idézőjel sztringhez SQLite-ban: ha a modell pl. WHERE c.name = "Groceries"-t ír 'Groceries' helyett, a sqlglot a "Groceries"-t oszlopnévnek (exp.Column) értelmezi, és a validate_sql() (src/app.py) Nem létező oszlop: Groceries hibával elutasítja.

JSON séma eltérés vagy csonkolás: pl. a modell query kulcsot használt sql helyett, kihagyta a reasoning mezőt, vagy a max_tokens=512 limit miatt félbeszakadt a JSON.

Hogyan látod meg azonnal a pontos okot?
Jelenleg a main blokk nem írja ki sem a hibaüzenetet, sem a modell reasoning mezőjét. Ha a ask() visszatérési dictionary-jébe (src/app.py) felveszed a "final_error": final["error"] és "raw": final["raw"] mezőket, és kiíratod a first_pass_error-ral és a reasoning-gel együtt, pontosan látszani fog, miért lett None.

2. Milyen felületen érdemes nézegetni és tesztelni az adatbázist?

Mivel a data/receipts.db egy helyi SQLite fájl, ezek a legkényelmesebb eszközök hozzá:

DB Browser for SQLite (https://sqlitebrowser.org/) — A legegyszerűbb, ingyenes, kifejezetten SQLite-ra készült asztali program.

Browse Data fülön táblázatosan szűrve böngészheted a 4 táblát (így könnyű jó tesztkérdéseket kitalálni, pl. refundok vagy eltérő default_category_id esetek alapján).

Execute SQL fülön azonnal le tudod futtatni a modellek által írt SQL-t és a saját referencia-lekérdezésedet is.

DBeaver Community (https://dbeaver.io/) — Ha profibb felületet szeretnél: automatikusan rajzol ER-diagramot a táblák közti idegen kulcsokról, és nagyon jó az SQL-szerkesztője (automatikus kiegészítés, futtatási terv).

Közvetlenül az IDE-ben (VS Code / Cursor / stb.): a SQLite Viewer bővítménnyel egy kattintással táblázatként megnyílik a receipts.db, az SQLTools (+ SQLite driver) bővítménnyel pedig .sql fájlból futtathatsz lekérdezéseket.

Pythonból, webes felületen: a Datasette (pip install datasette, majd datasette data/receipts.db) elindít egy böngészős felületet, ahol kattintással lehet szűrni, csoportosítani és SQL-t futtatni.

3. Hol tudsz pontosan utánajárni a tokenáraknak?

A két általad használt szolgáltató hivatalos oldalai:

OpenAI

Hivatalos árlista: https://platform.openai.com/docs/pricing (és https://openai.com/api/pricing/)

Saját aktuális fogyasztás / költség: https://platform.openai.com/usage

A kódban szereplő gpt-4o-mini / gpt-4o-mini-2024-07-18 ára valóban $0.15 / 1M input token és $0.60 / 1M output token (cached input és Batch API esetén 50% kedvezmény).

Groq

Hivatalos árlista: https://groq.com/pricing/

Modellek listája, kontextusablak és rate limitek: https://console.groq.com/docs/models

Saját fogyasztás és csomag (Free vs. Developer): https://console.groq.com/settings/billing

Megjegyzés a qwen/qwen3.8-27b árához a src/app.py-ban: a Groq Free Tier-én valóban $0.00 (szigorú percenkénti/napi limitekkel), a fizetős Developer Plan-en viszont $0.80 / 1M input token és $4.00 / 1M output token. Ha fair költség-összehasonlítást szeretnél készíteni az OpenAI-jal, érdemes a Developer Plan árait használni (és megjegyezni a dokumentációban, hogy a tesztelés Free Tier-en futott).

Több szolgáltató összehasonlításához egyszerre:

https://artificialanalysis.ai/ (ár, sebesség, minőség összehasonlítás)

LiteLLM gépileg is feldolgozható árlistája: https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json

Ha szeretnéd, szívesen kiegészítem a src/app.py-t a részletesebb hibakiírással (hogy rögtön lássuk, miért lett None), és átnézhetjük együtt a konkrét kimenetet is.

és hogyan tudom használni a db browser for sqlite-ot?

Íme a lépésről lépésre útmutató Windowsra, kifejezetten a data/receipts.db fájlhoz:

1. Telepítés

Töltsd le innen: https://sqlitebrowser.org/dl/ → Standard installer for 64-bit Windows

Vagy PowerShellből egy paranccsal:

powershell
winget install DBBrowserForSQLite.DBBrowserForSQLite

Telepítés után a DB Browser (SQLite) ikont indítsd el (a SQLCipher verzióra nincs szükség).

2. Az adatbázis megnyitása

Kattints a bal felső sarokban az Open Database gombra (vagy Ctrl+O), és válaszd ki a data/receipts.db fájlt (vagy egyszerűen húzd bele a fájlt az ablakba).

Tipp: Használhatod a File → Open Database Read Only opciót is, így biztosan nem írsz át véletlenül semmit a tesztadatbázisban.

3. A 3 fül, amit használni fogsz

Database Structure (séma megtekintése)

Itt látod egyben a 4 táblát (categories, merchants, receipts, line_items), az oszlopneveket, típusokat és az idegen kulcsokat.

Browse Data (táblák böngészése, kérdések kitalálása)

A Table: legördülő listában válassz ki egy táblát.

Minden oszlop tetején van egy Filter (szűrő) mező:

Pl. a receipts táblában írj 2025-03-at a purchase_date alá → rögtön látod az összes 2025. márciusi nyugtát.

Írj 1-et az is_refund alá → látod a visszatérítéseket és az original_receipt_id kapcsolataikat.

Ez a legjobb hely arra, hogy szemrevételezd az adatokat és valós, érdekes tesztkérdéseket találj ki.

Execute SQL (modellek SQL-jének ellenőrzése)

Másold be ide a modell által generált SQL lekérdezést.

Futtatás: kék Play (▶) gomb vagy Ctrl+Enter (a teljes szerkesztő futtatásához F5).

Alatta két ablakban látod:

felül a lekérdezés eredménytábláját,

alul a státuszt / esetleges SQLite hibaüzenetet és a visszaadott sorok számát.

A kis + (Open a new tab) gombbal több SQL fület is nyithatsz, így egymás mellett össze tudod hasonlítani a saját referencia-lekérdezésed eredményét a Groq és az OpenAI modell eredményével.

4. Két hasznos dolog, amire figyelj a projektednél

Ha újragenerálod az adatbázist (data/generate_db.py): előtte zárd be a fájlt a DB Browserben (File → Close Database), különben Windows alatt a nyitott fájl miatt az os.remove(DB_PATH) engedélyhibát dobhat.

Két beépített buktató, amit érdemes ellenőrizni a modellek SQL-jén:

Kategória-join: a line_items tételek 20%-a eltér a bolt default_category_id-jától — tehát kategória szerinti költésnél a jó SQL a line_items.category_id-t köti össze a categories-szal, nem a merchants.default_category_id-t.

Visszatérítések (is_refund = 1): negatív line_total és total_amount értékekkel szerepelnek; ellenőrizd, hogy a modell nettó összeget számol-e (benne hagyva a refundokat), vagy kiszűri-e őket is_refund = 0-val.

az adatbázist nem fogom többet bántani, tehát nem fogom újra generálni, csak és kizárólag SELECT lekérdezéseket adhatnak majd a modellek, tehát ők sem szerkeszthetik.

Itt a teljes feladat szövege:
[Skip to content](https://softeng-extra-assignments.ftsrg.org/c/1/a/23g/#main)
Szoftvertechnológia - BMEVIMIAB04 2026/27/1
Gonda Zoltán Sebestyén
Student
[Assignments](https://softeng-extra-assignments.ftsrg.org/c/1/)
[My work](https://softeng-extra-assignments.ftsrg.org/c/1/work/)
[Results](https://softeng-extra-assignments.ftsrg.org/c/1/results/)
23g — Engineering an LLM feature like software (Text-to-SQL, receipts)
Variant of assignment 23: [23 — Engineering an LLM feature like software](https://softeng-extra-assignments.ftsrg.org/c/1/a/23/). You can register for one variant of an assignment only.
Category
Software with LLMs inside
Type
Build and evaluate
Expected hours
9–12 hours
Expected level
★★☆Level 2 of 3
Allocation
FCFS
XP up to
120
Capacity
1
Work
Individual
Registered
Requires: summary_level ≥ 13 (met)
Question
Does treating prompts like code catch regressions that informal prompt editing misses? Treating prompts like code means versioning them, testing them against a fixed evaluation set and validating their output. You build a small LLM feature, change its prompt five times in ways that look like improvements, and check what each change really did.
Your variant
Database: build a small SQLite database from synthetic receipts you generate. Use a few tables, for example merchants, receipts, line items and categories, with a few hundred rows in total. Describe your schema in your plan.
Feature: given a question in plain English, for example "How much did I spend on groceries in March?", return a SQL query in structured form, then run it and return the answer.
Evaluation set: 50 questions, each with a correct SQL query you write. Awkward questions could include ambiguous time periods, refunds, questions needing joins or grouping, and questions the data cannot answer.
Correct: the query's result matches the result of your correct query (execution accuracy), not the query text.
Validation: the query must be a single SELECT, use only tables and columns in your schema, and run without error within a time limit. Open the database read-only, for example with file:receipts.db?mode=ro. Decide what the fallback does for questions the data cannot answer.
Prior knowledge: basic SQL.
Background
In ordinary software, a change is reviewed and tested before it ships. LLM features are often changed by editing a prompt and trying a few inputs. Practitioners recommend validators, standards and guardrails for prompts. Yet studies of open-source projects suggest that only a minority of prompt changes are documented, and few are tested. A prompt edit that fixes one case can quietly break others, and a switch to another model or provider can shift behaviour without any code change. This exercise tests, at a small scale, whether the engineering habits we apply to code actually catch such regressions. Finding relevant literature on the topic is part of your task.
What you'll need
You provide:
Your own AI: access to two models, ideally from different providers or model families. You can use your own API account or subscription, or open-weight models on your own machine (for example via Ollama). You pay for this yourself.
A programming language of your choice (Python is the easiest).
A schema validation library, for example Pydantic or jsonschema in Python.
Git, for versioning your prompts.
Synthetic data you generate, or public data whose licence allows this use.
Prior knowledge: basic programming and calling a model API. Your variant may need more (for example basic SQL).
What to do
Build the feature. Write a small program that takes one input from your domain, calls a model and returns structured output. The feature type and domain are set by your variant. Keep the prompt in its own file under Git. Commit every prompt version with a message saying what changed and why.
Build the evaluation set. Create 50 labelled examples, including 10 awkward ones (edge cases, ambiguous or messy inputs). Use synthetic or public data only. Write and check the labels yourself, and decide exactly what counts as correct. Freeze the set before your first prompt change: commit it and note the commit hash. Keep a separate handful of scratch examples for informal tries.
Add structured output with validation. Define a schema for the output and validate every response against it. Add a fallback for responses that fail validation. Examples are a retry with the error message, a simpler prompt, or a safe default marked as a fallback. Choose a fallback and justify it.
Run a baseline. Run the evaluation set on your first prompt version (v0). Account for run-to-run variation as you decided in your research plan.
Make five prompt changes. Each change should look like a real improvement a developer might make, for example:
clearer instructions;
an added example;
stricter format rules;
a shorter prompt to save cost;
a new rule for a case that failed.
Decide in your plan whether the changes build on each other or each starts from v0.
Judge each change informally first. Before each full run, try the change on your scratch examples, the way a developer would. Write down your verdict (keep or revert) and your reason.
Run the evaluation set on each version. Handle run-to-run variation as you decided in your plan. Record the result for every example, not only the totals.
Change the model. Run the evaluation set on your second model, as a provider change would. Use every prompt version if your budget allows, or at least v0 and your final version.
Compare. For each change, set your informal verdict against the evaluation result. List the regressions that looked like improvements. Include examples that went from correct to wrong even when overall accuracy rose.
What is measured
What
Recorded per
Accuracy, as defined for your variant
prompt version, model, run
Validation failures before the fallback
prompt version, model, run
Fallbacks used, and how often the fallback answer was correct
prompt version, model, run
Result per example, and flips from correct to wrong and from wrong to correct
prompt version, model
Tokens and cost
prompt version, model, run
Informal verdict and reason
prompt change
Rules
Keep the evaluation set fixed. Changing it while you tune the prompt hides regressions. If you find a wrong label, fix it, rerun every version and report the fix.
Do not tune prompts on the evaluation set. Use your scratch examples for informal tries.
Count fallback answers honestly. A fallback must not hide failures in your accuracy figure: report fallbacks separately.
Account for run-to-run variation where applicable. A small change in accuracy may be noise rather than a regression. Decide in your research plan how you handle it and justify your choice.
Data: use synthetic or public data only. Never use real receipts or e-mails of real people, including your own. Check the licence of any public data, and remove names, addresses, card numbers and similar details.
Keep to your own budget. Log tokens and cost for every run.
Use the same model settings (temperature and others) throughout, and log them.
AI tools: bring your own
Bring your own AI: the course provides no API keys, accounts or AI budget. You are responsible for the AI tools and models you use (your own subscription or API account, or open-weight models on your own machine) and for their cost. Keep to a budget you can afford, log tokens and cost, and say in the report which models you used. A finding obtained with a small open model is still a finding.
You may also use AI assistants for the analysis and the writing. Say where and how, as you would cite any other source.
Keep the complete log of every conversation and agent run with AI tools for this exercise, including those for the analysis and the writing. You hand in all of them with the report: the full logs, not a selection or a summary.
Assessment
Criteria we use to evaluate your work:
Careful execution: conditions controlled, data complete
Analysis, including threats to validity and what the result does not show
Reporting and reproducibility
Your activity at the poster session, and the quality and professional depth of your answers to technical questions about your solution
A clearly reported negative or surprising result scores as well as a positive one.
We may award full, partial or no XP based on the quality of the work produced.
Phases

1. Research plan — Submission
   Deadline: 2026-11-30 12:00 · [Submit](https://softeng-extra-assignments.ftsrg.org/c/1/work/23g/plan/)
   Hand in a research plan of one to two pages that answers:
   Feature and data: what exactly your feature returns, how you will create the 50 examples and the 10 awkward ones, and what counts as a correct answer.
   Prompt changes: the five changes you plan, why each looks like an improvement, and whether they build on each other.
   Models and budget: your two models (name, provider, how you access them), your settings, and your cost estimate per run and in total.
   Regressions: how you will decide that a change is a regression rather than run-to-run noise, and how you will handle run-to-run variation (and why).
   Predictions the report can check: which of your five changes will lower accuracy, how many regressions your informal checks will miss, and how much accuracy will change on the second model.
2. Research and report — Submission
   Deadline: 2026-12-11 12:00 · [Submit](https://softeng-extra-assignments.ftsrg.org/c/1/work/23g/report/)
   Hand in three files.
   Report (4 to 6 pages), with these sections:
   question;
   why it matters, citing at least one published source;
   setup;
   results, including accuracy, validation failures and cost per prompt version and model, the informal verdicts against the evaluation results, and the regressions that looked like improvements;
   threats to validity;
   what you would do with ten times the time.
   Data, scripts and run log: one .zip with your data and scripts, so that someone else can rerun the analysis, and a run log: model names and versions, tool and harness versions, dates, settings, the exact prompts, and the number of runs per condition.
   AI chat logs: one .zip with the complete logs of every conversation and agent run with AI tools for this exercise, exported as they are: all of them, not a selection or a summary. Use as many files as you need, and add a README.md that says what each file is: the tool and model, the date, and which part of the work it belongs to.
3. Poster session — Defense: Poster session
   Deadline: 2026-12-11 18:00 · [Open phase](https://softeng-extra-assignments.ftsrg.org/c/1/work/23g/poster/)
   Your task is to make an A2 poster about your work and to present it in person at a poster session.
   The poster. It introduces your topic, your experiments, your results, the key decisions you made and the lessons you learned. Put the assignment id, 23g, big and legible in the top left corner of the poster, and your name on it (at least your family name).
   Before the session. Upload the poster as a PDF before your poster session starts. Print the poster and bring it with you. Printing can take 1-2 days, so do not leave it to the last day.
   At the session. You present your poster in a themed session. Expect questions from your peers and from the teaching staff about your problem, your solution and what you handed in. Peers also rate the posters.
   Scheduling. Mark the sessions you can attend by the deadline; your session is shown once the teachers confirm the allocation.
4. Feedback — Feedback
   Deadline: 2026-12-18 12:00 · [Give feedback](https://softeng-extra-assignments.ftsrg.org/c/1/work/23g/feedback/)
   Fill out the questionnaire to provide feedback.
   Times in Europe/Budapest.

Jól értem, hogy következő lépésként ki kell találnom az 50 kérdést, hozzájuk az 50 lekérdezést, meg a 8 informálisat, ami megpróbálja a lehető legjobban lefedni az egész adatbázis működését?
SZIGORÚAN csak ASSZISZTÍVAN segíts

Igen, nagyjából pontosan jól érted a sorrendet — a következő lépés az evaluation halmaz (50 példa) és a scratch halmaz (8 példa) összeállítása és befagyasztása, mielőtt bármit módosítanál a v0 prompton.

Van azonban néhány fontos szakmai szempont, amire érdemes figyelned közben:

1. A 8 informális (scratch) halmaz célja kicsit más

Az 50-es evaluation halmaznak kell minél teljesebben lefednie az adatbázis működését (egyszerű szűrések, joinok, csoportosítások, időszakok, refundok, default_category_id vs. line_items.category_id eltérések, plusz a 10 awkward eset).

A 8-as scratch halmaznak ezzel szemben nem az a célja, hogy tökéletesen lefedje az egész adatbázist, hanem hogy egy reális, „fejlesztői gyorspróba” készlet legyen — hiszen a feladat kutatási kérdése pont az, hogy az informális tesztelés milyen regressziókat nem vesz észre.

A legfontosabb szabály: a 8 scratch és az 50 eval példa teljesen különálljon (ne legyen köztük átfedés, és a promptokat soha ne az 50-es halmaz alapján hangold).

2. Nem minden példához tartozik feltétlenül SQL

A 10 awkward példában érdemes olyan kérdéseket is tartani, amiket az adatbázis nem tud megválaszolni (a feladat külön említi: „questions the data cannot answer”).

Ezeknél a helyes címke nem egy SQL lekérdezés lesz, hanem az, hogy answerable = false és sql = null (a maradék, megválaszolható példákhoz tartozik referencia-SQL).

3. Három dolog, amit rögzíts még a befagyasztás előtt

Pontos összehasonlítási szabály (execution accuracy): Mivel az eredményhalmazt hasonlítod össze, előre döntsd el, mi számít egyezésnek:

lebegőpontos számok kerekítése/toleranciája (SQLite REAL összeadásnál előfordulhat 123.40000000000001),

sorrend számítson-e (csak akkor, ha a kérdés rendezést/top-N-t kér, vagy mindig),

üres SUM() esetén a [(None,)] és [(0,)] ekvivalensnek számít-e.

Címkék ellenőrzése: Minden referencia-SQL-t futtass le egyszer (pl. DB Browserben), hogy biztosan azt adja vissza, amit a kérdés jelent — ha később hibás címkét találsz, a szabály szerint minden addigi prompt-verziót újra kell futtatni.

Git befagyasztás: Commitold a v0 promptot (prompts/text_to_sql.txt) és külön az 50-es evaluation halmazt még az első prompt-módosítás (v1) előtt, és jegyezd fel az evaluation halmaz commit hash-ét.

4. Egy apró javaslat még a v0 baseline futtatás előtt

Mielőtt ráküldöd az 50 kérdést mindkét modellre, a saját programodat (src/app.py) érdemes 1–2 scratch példán letesztelni és kideríteni, hogy az előző futásnál miért lett az egyik modellnél SQL: None — nehogy a validátorod vagy a logolásod egy apró hibája torzítsa el a teljes v0 mérést.

Ha bármelyik tervezési döntésnél (pl. kérdéstípusok aránya, összehasonlító logika, vagy a naplózás formátuma) elakadsz, kérdezz nyugodtan!

most kipróbáltam egy másik scratch példát, és ugyanúgy a groq modell ad egy kész sql lekérdezést, viszont az openai none-t ad

Így vakon nehéz megmondani, mi történik az OpenAI ágon, mert a src/app.py jelenleg elnyeli a hiba okát és a modell nyers válaszát (és a reasoning mezőt sem írja ki).

Két dolgot nézz meg, amiből 10 másodperc alatt kiderül a pontos ok:

1. A mostani kimenetben mi szerepel a Státusz: és Fallback: sorban az OpenAI-nál?

Ha Státusz: ok → az OpenAI modell maga döntött úgy, hogy answerable: false, sql: null (ilyenkor a reasoning mezőben leírta, miért).

Ha Státusz: fallback_failed → mindkét körben kivételre futott a call_and_validate() (src/app.py), és eldobta a választ (pl. validate_sql hiba, Pydantic sémaeltérés vagy SQLite hiba miatt).

2. Írasd ki a hibaüzenetet és a nyers választ

A ask() visszatérési dictionary-jébe (src/app.py) vedd fel ezt a két mezőt is:

"final_error": final["error"]

"final_raw": final["raw"]

Majd a main blokkban (src/app.py) írasd ki:

res["first_pass_error"]

res["final_error"]

res["final_raw"]

(Ez egyébként később a méréshez és a riporthoz is kelleni fog, mert a feladat kéri a validációs hibák okainak naplózását.)

Ha lefuttatod ezekkel és bemásolod ide a konzol kimenetét, rögtön meg tudjuk nézni, hogy a prompt, a validate_sql, vagy maga a modell válasza okozza-e a None-t.

a 8 és 50-es csomaggal még nem tiszta pár dolog:
A fejlesztői gyorspróba készletnek mi a célja, ha ne az, hogy lefedje minél nagyobb részét a működésnek, minél kevesebb tesztlekérdezéssel?
Miért ne legyen köztük átfedés?

Nagyon jó kérdés — valójában pontosan a kísérlet módszertani lényegére tapintottál rá.

1. Akkor mi a célja a 8-as gyorspróba (scratch) készletnek?

Pont az, amit írsz — az előző válaszomban ezt érdemes pontosítani:

Teljesen jó és reális, ha a 8 scratch példa józan ésszel többféle esetet is megpróbál érinteni (pl. sima összegzés, join, dátum, refund, megválaszolhatatlan kérdés), ahogy egy alapos fejlesztő a gyakorlatban is csinálná, amikor gyorsan letesztel egy prompt-módosítást.

Sőt: a kísérleted annál erősebb lesz! Ha egy értelmesen összeállított 8-as gyorspróba is elszalaszt olyan regressziókat, amiket az 50-es eval elkap, az sokkal meggyőzőbb eredmény, mintha szándékosan gyenge 8 példával tesztelnél.

A szerepe a munkafolyamatban az informális döntés szimulálása: minden prompt-változtatást (v1..v5) először ezen a 8 példán próbálsz ki, ezek alapján döntöd el, hogy „megtartanám / visszavonnám”, és csak utána nézed meg, mit mutat valójában az 50-es evaluation halmaz.

Amit kerülni kell: a scratch ne váljon „titkos mini-evallá” (ne tegyél bele utólag olyan eseteket, amiket az 50-es eval futtatásakor láttál elbukni).

2. Miért ne legyen átfedés a 8-as és az 50-es között?

Ez pontosan ugyanaz az elv, mint gépi tanulásban a dev (validációs) és a test halmaz szétválasztása (data leakage elkerülése):

Kifejezett feladatszabály: „Do not tune prompts on the evaluation set. Use your scratch examples for informal tries.” Ha egy kérdés mindkét halmazban szerepel, akkor amint a scratch alapján javítasz a prompton, az evaluation halmaz egy részére is ráhangoltál.

Torzítaná az eredményt: 8 átfedő példa az 50-es halmaz 16%-a. Ezeken a pontosság mesterségesen jobb lenne (hiszen pont ezekre ellenőrizted a promptot), miközben a valódi kérdés az, hogyan viselkedik a prompt olyan bemeneteken, amiket szerkesztés közben nem néztél.

Módszertani hitelesség: Ha a kiértékelés részben ugyanazokon a kérdéseken fut, mint az informális teszt, akkor a két mérés nem független, és nem tudod tisztán megmutatni, mely regressziókat nem vette észre az informális ellenőrzés.

Röviden: a témakörök (pl. kategória-szűrés, refund, dátum, nem megválaszolható kérdés) nyugodtan szerepelhetnek mindkét halmazban, csak a konkrét kérdések legyenek mások a 8-asban és az 50-esben.
