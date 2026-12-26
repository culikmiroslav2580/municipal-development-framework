# BANÍK 4B — vizuálna identita a testovací pilot

- Vlastná značka: banícka prilba s lampou, tmavozelená a mosadzná paleta, vstup z dashboardu a responzívny slovenský chat.
- Vercel Preview: `portal/api/banik.py` používa deterministický existujúci router. GET oznamuje dostupnosť, POST spracúva JSON do 8 KiB. Mimo `VERCEL_ENV=preview` vracia 503; chýbajúca premenná tiež znamená vypnutie. Same-origin kontrola nie je autentifikácia; ochranu prístupu rieši nastavenie Vercel Preview projektu.
- `python tools/package_banik_preview.py` obnoví výhradne verejný runtime a jeho šesť konfiguračných súborov; súkromný eGov router je odstránený. Bez plateného modelu, súkromných databáz a živého RSS v tomto pilote. Otváracie hodiny, spoje a mestské údaje sú podmienené dostupnosťou a čerstvosťou zdrojov.
- `python portal/build.py` obnoví statický portál. Test portálu počíta s 12 stránkami a chatom namiesto tabuľky.
- Testovaný lokálne: 125 unittest testov, syntaktická kontrola JavaScriptu. Plnohodnotný GitHub Actions/preview smoke test čaká na zostavenie; lokálne nie je nainštalovaný pytest.
- PR #38 zostáva draft; bez zlúčenia do main a bez produkčného nasadenia.
