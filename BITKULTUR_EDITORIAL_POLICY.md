# BitKultur Learning — szerkesztési és publikációs szabályzat
**Verzió:** 1.3 | **Tulajdonosi jóváhagyás:** 2026-12-11

## Szerkesztési alapelvek
A BitKultur független információs központ. Az anyagok önfejlesztési és ismeretterjesztő célokat szolgálnak. A magyar referencia-kézirat alapján teljes angol, német és orosz változat készül. A szerzői megjelöléseket, arculatot, példákat, adatokat és forrásokat meg kell őrizni. A szakmai tartalom, fordítás és szükséges Lexikon-bővítés a szerkesztési munka része.

## Kiadás
A tulajdonos egyetlen jóváhagyása elegendő. Külön szakmai jóváhagyási JSON vagy TXT, felülvizsgálói azonosító, fejezetenkénti bizonyíték és jóváhagyási lenyomat nem kötelező. A korábbi dokumentumok megőrizhetők; meglévő jóváhagyási dokumentum esetén annak integritását a rendszer továbbra is ellenőrzi. Nem állítható elvégzett szakmai felülvizsgálat, ha nem történt meg.

A kiadás a staging ágból, a meglévő GitHub Actions Publication Pipeline segítségével vagy a védett main ágra irányuló pull requesttel történik. A tulajdonos engedélyezheti a nyelvi kiadások fokozatos megjelentetését. Az editorial/releases/<publication-id>.json állomány publication_id és languages mezője rögzíti a ténylegesen publikált nyelveket (a magyar referencia kötelező). A deklaráció nélküli kiadásoknál továbbra is mind a négy nyelv kötelező. Az automatizmus a deklarált kiadások meglétét, egyező fejezetsorrendjét és forráslistáját, nyelvváltóját és belső hivatkozásait ellenőrzi. Nem létező fordításra nem mutathat nyelvváltó; a későbbi nyelvi kiadásokkal együtt frissítendő a deklaráció és a navigáció. Az öt nyitóoldal szinkronizálása, a Pages telepítése és a nyilvános HTTP-tartalomellenőrzés megmarad. Technikai hibát nem szabad sikeres kiadásként jelenteni.

A meglévő cikkek és az örökölt állományok megőrzendők. Az infrastruktúra módosítása külön PR-ben történik. A main ág védelme és a visszaállíthatóság megmarad.
