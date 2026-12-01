# BitKultur Learning — kötelező szerkesztési és publikációs szabályzat
**Verzió:** 1.1 | **Tulajdonosi jóváhagyás:** 2026-12-01

## 1. Küldetés
A BitKultur független információs központ. Anyagai önfejlesztési és ismeretterjesztő célokat szolgálnak, nem személyre szabott befektetési tanácsok. A szerzői megjelöléseket és jóváhagyott arculatot meg kell őrizni.

## 2. Szakmai követelmények
Minden tényállítást, dátumot, számot, intézményi szerepet és jogszabályi státuszt elsődleges, hiteles forrás alapján ellenőrizni kell. Különüljön el a tény, a feltételezés, a példa és a következtetés. A források címe, intézménye, dátuma és URL-je legyen pontos, a hivatkozások ellenőrizhetők. A bizonytalanságokat világosan kell jelezni.

## 3. Nyelvezet
Természetes, igényes, közérthető, szakmailag pontos nyelvezet szükséges. A pénzügyi előismeret nélküli olvasót is figyelembe kell venni. Az önfejlesztési szemlélet nem kioktatás: változatos szerkezet, életszerű példák, érthető összefüggések, monoton ismétlések kerülése. Minden idegen és szakmai kifejezést első releváns előfordulásakor meg kell magyarázni. A magyar terminológia legyen következetes; például kriptoeszköz, cryptotárca, hidegtároló.

## 4. Négy teljes értékű változat
A jóváhagyott magyar referencia-kézirat mellett teljes angol, orosz és német változat kötelező. Valamennyi gondolatmenet, példa, számszerű adat, szakmai magyarázat, összefüggés, korlátozás, következtetés és forrás megőrzendő. Természetes helyi nyelvezet megengedett; önkényes rövidítés, elhagyás, összefoglalóra cserélés tilos. A szószám nem elfogadási kritérium. Minden fejezethez stabil, közös azonosító és tényleges szakmai összevetés szükséges. A felülvizsgálat eredménye egy rövid, azonosított szakmai jóváhagyásban rögzíthető; külön fejezetenkénti JSON-bizonyíték nem kötelező. A felülvizsgáló azonosítása és tényleges jóváhagyása kötelező; automatikus vagy kitalált szakmai jóváhagyás tilos.

## 5. Lexikon
A hiányzó fogalmak mind a négy nyelven kerüljenek a meglévő Lexikonba, duplikáció nélkül. Meglévő definíció és azonosító újrahasználata elsőbbséget élvez. A cikkből működő belső hivatkozás vezessen a megfelelő fogalmakhoz. Ellenőrizni kell az azonosítók egyediségét és a nyelvi megfelelést.

## 6. Közzétételi kapu
Mentés (Git commit és visszaállítható ág), staging, nyelvi és szakmai ellenőrzés, technikai tesztek, majd publikáció. A négy nyelvi oldal fejezeteinek sorrendje és forráskészlete egyezzen. Ellenőrizni kell a nyelvváltót, a Lexikont, az összes belső hivatkozást és az oldal elérhetőségét. Az egyszerű szakmai jóváhagyásban vagy a korábbi review JSON-ban rögzített SHA-256 lenyomatok kötik az ellenőrzést a tényleges állományokhoz. Módosítás esetén új ellenőrzés szükséges. A telepítés csak sikeres ellenőrzés után indulhat. A tényleges LIVE állapotot HTTP-lekéréssel és tartalmi ellenőrzéssel kell igazolni mind a négy URL-en; enélkül nem adható teljes PASS. Hibánál a visszaállítás vagy az élesítés leállítása és a pontos akadály jelentése kötelező.

## 7. Átmeneti rendelkezés
A v1.0 előtti publikációk érintetlenül maradnak; jelenlegi állománylenyomatuk rögzíthető, de ez nem tartalmi elfogadás. A már ismert DIGITAL BONDS tartalmi hiányosság nyitott. Bármely korábbi cikk módosításakor a teljes négy nyelvi ellenőrzés alkalmazandó. Új cikket vagy cikkmódosítást nem szabad örökölt kivétellé nyilvánítani.

## 8. Hatáskör
A szabályzat és a kötelező ellenőrzési kapu módosítása, megkerülése vagy gyengítése kizárólag kifejezett tulajdonosi jóváhagyással történhet. A fejlesztői jelentésben a tényleges eredmények, commitok, URL-ek, tesztek és korlátok szerepeljenek.

## 9. Automatizált kiadás — Publication Pipeline v1.0
A publikáció kiadásához **egyetlen, kifejezett tulajdonosi indítás** elegendő, ha a teljes szakmai felülvizsgálat és a négy kézirat igazoltan kész. Az indítás a main ágon, a GitHub Actions `BitKultur Publication Pipeline v1.0` munkafolyamatban történik, a staging ág és a publikáció-azonosító megadásával. A tulajdonosi kiadási engedély **nem helyettesíti** a tényleges, azonosított szakmai felülvizsgáló döntését. Az `editorial/reviews/<publication-id>.txt` egyszerű szöveges jóváhagyás (vagy a korábbi JSON) elegendő. A rövid dokumentumban a tényleges szakmai felülvizsgáló neve, időpontja, döntése, tartalmi, forrás- és Lexikon-ellenőrzésének eredménye, valamint a négy kézirat és az érintett Lexikon-definíciók automatikusan számítható SHA-256 lenyomata szerepel. A program nem hozhat szakmai PASS döntést a felülvizsgáló helyett.

A program automatikusan érvényesíti az egyszerűsített, szerkezeti és tartalmi jóváhagyási kaput, szinkronizálja mind az öt nyitóoldalt, majd csak sikeres eredmények esetén továbbítja a kiadást a main ágra. A meglévő GitHub Pages munkafolyamat élesít és HTTP-tartalomellenőrzést végez. **A GitHub Actions futásának sikeres befejezése önmagában nem helyettesíti a LIVE ellenőrzés eredményét.** Hiba vagy hiányzó szakmai jóváhagyás esetén a rendszer leáll, nem ad ki hamis PASS-t. A jóváhagyás a konkrét, SHA-256 lenyomatokkal azonosított kéziratokra vonatkozik; kéziratmódosítás után új szakmai ellenőrzés szükséges.

A megbízható kiadási programok, az ellenőrző scriptek, a szabályzat és a legacy baseline módosítását külön, ellenőrzött infrastruktúra-PR-ben kell átvezetni; publikációs staging ág nem írhatja felül ezeket a kiadás során.
