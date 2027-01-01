# -*- coding: utf-8 -*-
"""
Takip edilen tüm varlıkların merkezi kataloğu.
Yeni hisse, coin, altın veya döviz eklemek için bu dosyayı düzenlemeniz yeterlidir.

Kategoriler:
  - bist30  : BIST 30 hisseleri (aynı zamanda bist100 içinde de yer alır)
  - bist100 : BIST 100 hisseleri (BIST 30 dahil toplam 100 hisse)
  - coin    : Kripto paralar (Binance / CoinGecko)
  - altin   : Altın ve değerli madenler
  - doviz   : Döviz kurları (TRY bazlı)
  - endeks  : Borsa endeksleri (BIST 100, BIST 30, S&P 500, NASDAQ vb.)
  - abd     : Popüler ABD hisseleri
"""

# (symbol, display_name, yahoo_ticker, aliases)
BIST30_LIST = [
    ("AKBNK", "Akbank", "AKBNK.IS", "akbank banka"),
    ("ALARK", "Alarko Holding", "ALARK.IS", "alarko holding enerji"),
    ("ASELS", "Aselsan", "ASELS.IS", "aselsan savunma"),
    ("ASTOR", "Astor Enerji", "ASTOR.IS", "astor enerji trafo"),
    ("BIMAS", "BİM Birleşik Mağazalar", "BIMAS.IS", "bim magaza market perakende"),
    ("BRSAN", "Borusan Boru", "BRSAN.IS", "borusan boru sanayi"),
    ("EKGYO", "Emlak Konut GYO", "EKGYO.IS", "emlak konut gyo"),
    ("ENKAI", "Enka İnşaat", "ENKAI.IS", "enka insaat"),
    ("EREGL", "Ereğli Demir Çelik", "EREGL.IS", "eregli erdemir demir celik"),
    ("FROTO", "Ford Otosan", "FROTO.IS", "ford otosan otomotiv"),
    ("GARAN", "Garanti BBVA", "GARAN.IS", "garanti bbva banka"),
    ("GUBRF", "Gübre Fabrikaları", "GUBRF.IS", "gubre fabrikalari gubretas"),
    ("HEKTS", "Hektaş", "HEKTS.IS", "hektas tarim"),
    ("ISCTR", "İş Bankası (C)", "ISCTR.IS", "is bankasi isbank c banka"),
    ("KCHOL", "Koç Holding", "KCHOL.IS", "koc holding"),
    ("KONTR", "Kontrolmatik", "KONTR.IS", "kontrolmatik teknoloji"),
    ("TRALT", "Türk Altın (eski KOZAL)", "TRALT.IS", "turk altin isletmeleri koza altin kozal madencilik"),
    ("KRDMD", "Kardemir (D)", "KRDMD.IS", "kardemir demir celik"),
    ("MGROS", "Migros", "MGROS.IS", "migros market perakende"),
    ("OYAKC", "Oyak Çimento", "OYAKC.IS", "oyak cimento"),
    ("PETKM", "Petkim", "PETKM.IS", "petkim petrokimya"),
    ("PGSUS", "Pegasus", "PGSUS.IS", "pegasus havayollari ucak"),
    ("SAHOL", "Sabancı Holding", "SAHOL.IS", "sabanci holding"),
    ("SASA", "Sasa Polyester", "SASA.IS", "sasa polyester"),
    ("SISE", "Şişecam", "SISE.IS", "sisecam sise cam"),
    ("TCELL", "Turkcell", "TCELL.IS", "turkcell iletisim telekom"),
    ("THYAO", "Türk Hava Yolları", "THYAO.IS", "thy turk hava yollari turkish airlines"),
    ("TOASO", "Tofaş Oto. Fab.", "TOASO.IS", "tofas oto otomotiv fiat"),
    ("TUPRS", "Tüpraş", "TUPRS.IS", "tupras petrol rafineri"),
    ("YKBNK", "Yapı Kredi Bankası", "YKBNK.IS", "yapi kredi ykb banka"),
]

# BIST 30 dışı BIST 100 hisseleri (70 adet)
BIST100_EXTRA_LIST = [
    ("AEFES", "Anadolu Efes", "AEFES.IS", "anadolu efes icecek"),
    ("AGHOL", "AG Anadolu Grubu Holding", "AGHOL.IS", "anadolu grubu holding"),
    ("AHGAZ", "Ahlatcı Doğal Gaz", "AHGAZ.IS", "ahlatci dogal gaz"),
    ("AKCNS", "Akçansa", "AKCNS.IS", "akcansa cimento"),
    ("AKFGY", "Akfen GYO", "AKFGY.IS", "akfen gyo"),
    ("AKFYE", "Akfen Yenilenebilir Enerji", "AKFYE.IS", "akfen yenilenebilir enerji"),
    ("AKSA", "Aksa Akrilik", "AKSA.IS", "aksa akrilik kimya"),
    ("AKSEN", "Aksa Enerji", "AKSEN.IS", "aksa enerji"),
    ("ALFAS", "Alfa Solar Enerji", "ALFAS.IS", "alfa solar enerji"),
    ("ARCLK", "Arçelik", "ARCLK.IS", "arcelik beyaz esya"),
    ("BERA", "Bera Holding", "BERA.IS", "bera holding"),
    ("BIENY", "Bien Yapı", "BIENY.IS", "bien yapi seramik"),
    ("BOBET", "Boğaziçi Beton", "BOBET.IS", "bogazici beton"),
    ("BRYAT", "Borusan Yatırım", "BRYAT.IS", "borusan yatirim"),
    ("BUCIM", "Bursa Çimento", "BUCIM.IS", "bursa cimento"),
    ("CANTE", "Çan2 Termik", "CANTE.IS", "can2 termik enerji"),
    ("CCOLA", "Coca-Cola İçecek", "CCOLA.IS", "coca cola icecek"),
    ("CIMSA", "Çimsa", "CIMSA.IS", "cimsa cimento"),
    ("CWENE", "CW Enerji", "CWENE.IS", "cw enerji solar"),
    ("DOAS", "Doğuş Otomotiv", "DOAS.IS", "dogus otomotiv"),
    ("DOHOL", "Doğan Holding", "DOHOL.IS", "dogan holding"),
    ("ECILC", "Eczacıbaşı İlaç", "ECILC.IS", "eczacibasi ilac"),
    ("EGEEN", "Ege Endüstri", "EGEEN.IS", "ege endustri"),
    ("ENERY", "Enerya Enerji", "ENERY.IS", "enerya enerji"),
    ("ENJSA", "Enerjisa Enerji", "ENJSA.IS", "enerjisa enerji"),
    ("EUPWR", "Europower Enerji", "EUPWR.IS", "europower enerji"),
    ("EUREN", "Europen Endüstri", "EUREN.IS", "europen endustri"),
    ("GENIL", "Gen İlaç", "GENIL.IS", "gen ilac"),
    ("GESAN", "Girişim Elektrik", "GESAN.IS", "girisim elektrik"),
    ("GLYHO", "Global Yatırım Holding", "GLYHO.IS", "global yatirim holding"),
    ("GOZDE", "Gözde Girişim", "GOZDE.IS", "gozde girisim"),
    ("GWIND", "Galata Wind", "GWIND.IS", "galata wind enerji"),
    ("HALKB", "Halkbank", "HALKB.IS", "halkbank halk bankasi"),
    ("ISGYO", "İş GYO", "ISGYO.IS", "is gyo"),
    ("ISMEN", "İş Yatırım Menkul", "ISMEN.IS", "is yatirim menkul"),
    ("IZMDC", "İzmir Demir Çelik", "IZMDC.IS", "izmir demir celik"),
    ("KARSN", "Karsan Otomotiv", "KARSN.IS", "karsan otomotiv"),
    ("KAYSE", "Kayseri Şeker", "KAYSE.IS", "kayseri seker"),
    ("KCAER", "Kocaer Çelik", "KCAER.IS", "kocaer celik"),
    ("KMPUR", "Kimteks Poliüretan", "KMPUR.IS", "kimteks poliuretan"),
    ("KONKA", "Konya Kağıt", "KONKA.IS", "konya kagit"),
    ("KORDS", "Kordsa", "KORDS.IS", "kordsa teknik tekstil"),
    ("TRMET", "TR Anadolu Metal (eski KOZAA)", "TRMET.IS", "tr anadolu metal koza kozaa madencilik"),
    ("LOGO", "Logo Yazılım", "LOGO.IS", "logo yazilim"),
    ("MAVI", "Mavi Giyim", "MAVI.IS", "mavi giyim tekstil"),
    ("MIATK", "Mia Teknoloji", "MIATK.IS", "mia teknoloji"),
    ("MPARK", "MLP Sağlık (Medical Park)", "MPARK.IS", "medical park mlp saglik"),
    ("ODAS", "Odaş Elektrik", "ODAS.IS", "odas elektrik enerji"),
    ("OTKAR", "Otokar", "OTKAR.IS", "otokar otomotiv savunma"),
    ("PENTA", "Penta Teknoloji", "PENTA.IS", "penta teknoloji"),
    ("QUAGR", "QUA Granite", "QUAGR.IS", "qua granite"),
    ("REEDR", "Reeder Teknoloji", "REEDR.IS", "reeder teknoloji telefon"),
    ("SDTTR", "SDT Uzay ve Savunma", "SDTTR.IS", "sdt uzay savunma"),
    ("SKBNK", "Şekerbank", "SKBNK.IS", "sekerbank banka"),
    ("SMRTG", "Smart Güneş Enerjisi", "SMRTG.IS", "smart gunes enerji"),
    ("SOKM", "Şok Marketler", "SOKM.IS", "sok marketler perakende"),
    ("TABGD", "Tab Gıda", "TABGD.IS", "tab gida burger"),
    ("TAVHL", "TAV Havalimanları", "TAVHL.IS", "tav havalimanlari"),
    ("TKFEN", "Tekfen Holding", "TKFEN.IS", "tekfen holding"),
    ("TMSN", "Tümosan", "TMSN.IS", "tumosan motor"),
    ("TSKB", "TSKB", "TSKB.IS", "tskb sinai kalkinma bankasi"),
    ("TTKOM", "Türk Telekom", "TTKOM.IS", "turk telekom iletisim"),
    ("TTRAK", "Türk Traktör", "TTRAK.IS", "turk traktor"),
    ("TUKAS", "Tukaş", "TUKAS.IS", "tukas gida"),
    ("TURSG", "Türkiye Sigorta", "TURSG.IS", "turkiye sigorta"),
    ("ULKER", "Ülker Bisküvi", "ULKER.IS", "ulker biskuvi gida"),
    ("VAKBN", "VakıfBank", "VAKBN.IS", "vakifbank vakif bankasi"),
    ("VESBE", "Vestel Beyaz Eşya", "VESBE.IS", "vestel beyaz esya"),
    ("VESTL", "Vestel Elektronik", "VESTL.IS", "vestel elektronik"),
    ("YEOTK", "Yeo Teknoloji", "YEOTK.IS", "yeo teknoloji enerji"),
    # BIST Yıldız / Popüler Ek Hisseler (+40 -> toplam 140 BIST hissesi)
    ("ADGYO", "Adra GYO", "ADGYO.IS", "adra gyo"),
    ("AGESA", "AgeSA Hayat ve Emeklilik", "AGESA.IS", "agesa hayat emeklilik sigorta"),
    ("AKGRT", "Aksigorta", "AKGRT.IS", "aksigorta sigorta"),
    ("ALBRK", "Albaraka Türk", "ALBRK.IS", "albaraka turk katilim banka"),
    ("ALGYO", "Alarko GYO", "ALGYO.IS", "alarko gyo"),
    ("ANHYT", "Anadolu Hayat Emeklilik", "ANHYT.IS", "anadolu hayat emeklilik"),
    ("ANSGR", "Anadolu Sigorta", "ANSGR.IS", "anadolu sigorta"),
    ("ARZUM", "Arzum", "ARZUM.IS", "arzum kucuk ev aletleri"),
    ("ASUZU", "Anadolu Isuzu", "ASUZU.IS", "anadolu isuzu otomotiv"),
    ("AYGAZ", "Aygaz", "AYGAZ.IS", "aygaz enerji koc"),
    ("BAGFS", "Bandırma Gübre (Bagfaş)", "BAGFS.IS", "bagfas gubre"),
    ("BTCIM", "Batıçim", "BTCIM.IS", "baticim cimento"),
    ("CLEBI", "Çelebi Hava Servisi", "CLEBI.IS", "celebi hava servisi"),
    ("DEVA", "Deva Holding", "DEVA.IS", "deva holding ilac"),
    ("DOCO", "DO & CO", "DOCO.IS", "doco ikram havacilik"),
    ("DYOBY", "DYO Boya", "DYOBY.IS", "dyo boya"),
    ("EGSER", "Ege Seramik", "EGSER.IS", "ege seramik"),
    ("ERBOS", "Erbosan", "ERBOS.IS", "erbosan boru"),
    ("FENER", "Fenerbahçe Futbol", "FENER.IS", "fenerbahce futbol spor"),
    ("GSRAY", "Galatasaray Sportif", "GSRAY.IS", "galatasaray futbol spor"),
    ("BJKAS", "Beşiktaş Futbol", "BJKAS.IS", "besiktas futbol spor"),
    ("TSPOR", "Trabzonspor Sportif", "TSPOR.IS", "trabzonspor futbol spor"),
    ("INDES", "İndeks Bilgisayar", "INDES.IS", "indeks bilgisayar teknoloji"),
    ("JANTS", "Jantsa", "JANTS.IS", "jantsa jant otomotiv"),
    ("KARTN", "Kartonsan", "KARTN.IS", "kartonsan kagit"),
    ("KFEIN", "Kafein Yazılım", "KFEIN.IS", "kafein yazilim teknoloji"),
    ("KLKIM", "Kalekim", "KLKIM.IS", "kalekim kimya yapi"),
    ("KONYA", "Konya Çimento", "KONYA.IS", "konya cimento"),
    ("KRVGD", "Kervan Gıda", "KRVGD.IS", "kervan gida"),
    ("KZBGY", "Kızılbük GYO", "KZBGY.IS", "kizilbuk gyo"),
    ("NTGAZ", "Naturelgaz", "NTGAZ.IS", "naturelgaz enerji"),
    ("NUGYO", "Nurol GYO", "NUGYO.IS", "nurol gyo"),
    ("PARSN", "Parsan", "PARSN.IS", "parsan otomotiv"),
    ("PNSUT", "Pınar Süt", "PNSUT.IS", "pinar sut gida"),
    ("PRKME", "Park Elektrik", "PRKME.IS", "park elektrik enerji"),
    ("SARKY", "Sarkuysan", "SARKY.IS", "sarkuysan bakir"),
    ("SELEC", "Selçuk Ecza Deposu", "SELEC.IS", "selcuk ecza ilac"),
    ("TATGD", "Tat Gıda", "TATGD.IS", "tat gida"),
    ("TKNSA", "Teknosa", "TKNSA.IS", "teknosa perakende teknoloji"),
    ("YATAS", "Yataş", "YATAS.IS", "yatas mobilya"),
]

# Kripto paralar (Binance USDT paritesi)
# (symbol, display_name, binance_pair, aliases)
COIN_LIST = [
    ("BTC", "Bitcoin", "BTCUSDT", "bitcoin coin kripto btc"),
    ("ETH", "Ethereum", "ETHUSDT", "ethereum ether coin kripto eth"),
    ("BNB", "BNB (Binance Coin)", "BNBUSDT", "binance coin bnb kripto"),
    ("SOL", "Solana", "SOLUSDT", "solana sol coin kripto"),
    ("XRP", "Ripple (XRP)", "XRPUSDT", "ripple xrp coin kripto"),
    ("ADA", "Cardano", "ADAUSDT", "cardano ada coin kripto"),
    ("DOGE", "Dogecoin", "DOGEUSDT", "dogecoin doge meme coin kripto"),
    ("AVAX", "Avalanche", "AVAXUSDT", "avalanche avax coin kripto"),
    ("TRX", "TRON", "TRXUSDT", "tron trx coin kripto"),
    ("DOT", "Polkadot", "DOTUSDT", "polkadot dot coin kripto"),
    ("LINK", "Chainlink", "LINKUSDT", "chainlink link coin kripto"),
    ("LTC", "Litecoin", "LTCUSDT", "litecoin ltc coin kripto"),
    ("POL", "Polygon (POL)", "POLUSDT", "polygon matic pol coin kripto"),
    ("UNI", "Uniswap", "UNIUSDT", "uniswap uni defi coin kripto"),
    ("ATOM", "Cosmos", "ATOMUSDT", "cosmos atom coin kripto"),
    ("NEAR", "NEAR Protocol", "NEARUSDT", "near protocol coin kripto"),
    ("APT", "Aptos", "APTUSDT", "aptos apt coin kripto"),
    ("ARB", "Arbitrum", "ARBUSDT", "arbitrum arb coin kripto"),
    ("OP", "Optimism", "OPUSDT", "optimism op coin kripto"),
    ("SUI", "Sui", "SUIUSDT", "sui coin kripto"),
    ("INJ", "Injective", "INJUSDT", "injective inj coin kripto"),
    ("FET", "ASI / Fetch.ai", "FETUSDT", "fetch ai asi yapay zeka coin kripto"),
    ("RENDER", "Render", "RENDERUSDT", "render rndr ai coin kripto"),
    ("FIL", "Filecoin", "FILUSDT", "filecoin fil coin kripto"),
    ("AAVE", "Aave", "AAVEUSDT", "aave defi coin kripto"),
    ("SHIB", "Shiba Inu", "SHIBUSDT", "shiba inu shib meme coin kripto"),
    ("PEPE", "Pepe", "PEPEUSDT", "pepe meme coin kripto"),
    ("XLM", "Stellar", "XLMUSDT", "stellar xlm coin kripto"),
    ("ALGO", "Algorand", "ALGOUSDT", "algorand algo coin kripto"),
    ("HBAR", "Hedera", "HBARUSDT", "hedera hbar coin kripto"),
    ("ETC", "Ethereum Classic", "ETCUSDT", "ethereum classic etc coin kripto"),
    ("BCH", "Bitcoin Cash", "BCHUSDT", "bitcoin cash bch coin kripto"),
    ("ICP", "Internet Computer", "ICPUSDT", "internet computer icp coin kripto"),
    ("GRT", "The Graph", "GRTUSDT", "the graph grt coin kripto"),
    ("STX", "Stacks", "STXUSDT", "stacks stx coin kripto"),
    ("RUNE", "THORChain", "RUNEUSDT", "thorchain rune coin kripto"),
    ("TON", "Toncoin", "TONUSDT", "toncoin ton telegram coin kripto"),
    ("WIF", "dogwifhat", "WIFUSDT", "dogwifhat wif meme coin kripto"),
    ("BONK", "Bonk", "BONKUSDT", "bonk meme coin kripto"),
    ("SEI", "Sei", "SEIUSDT", "sei coin kripto"),
]

# Döviz kurları (Yahoo Finance TRY pariteleri)
FX_LIST = [
    ("USD/TRY", "Amerikan Doları", "USDTRY=X", "dolar usd amerikan dolari doviz"),
    ("EUR/TRY", "Euro", "EURTRY=X", "euro eur avro doviz"),
    ("GBP/TRY", "İngiliz Sterlini", "GBPTRY=X", "sterlin gbp ingiliz sterlini pound doviz"),
    ("CHF/TRY", "İsviçre Frangı", "CHFTRY=X", "frank chf isvicre frangi doviz"),
    ("EUR/USD", "Euro / Dolar Paritesi", "EURUSD=X", "eurusd parite euro dolar doviz"),
]

# USD çapraz kur üzerinden TRY'ye çevrilen dövizler (Yahoo: USD/XXX — tam 66+ günlük OHLC mum geçmişi!)
FX_CROSS_LIST = [
    ("CAD/TRY", "Kanada Doları", "CAD=X", "kanada dolari cad doviz"),
    ("AUD/TRY", "Avustralya Doları", "AUD=X", "avustralya dolari aud doviz"),
    ("JPY/TRY", "Japon Yeni", "JPY=X", "japon yeni jpy yen doviz"),
    ("AED/TRY", "BAE Dirhemi", "AED=X", "dirhem aed bae dubai doviz"),
    ("SAR/TRY", "Suudi Riyali", "SAR=X", "riyal sar suudi riyali doviz"),
    ("CNY/TRY", "Çin Yuanı", "CNY=X", "yuan cny cin yuani doviz"),
    ("NOK/TRY", "Norveç Kronu", "NOK=X", "norvec kronu nok doviz"),
    ("SEK/TRY", "İsveç Kronu", "SEK=X", "isvec kronu sek doviz"),
]

# Altın ve değerli madenler (ham kaynaklar + türetilmiş TRY fiyatları fetcher içinde hesaplanır)
METAL_SOURCE_LIST = [
    ("XAU/USD", "Ons Altın", "GC=F", "ons altin gold xau"),
    ("XAG/USD", "Ons Gümüş", "SI=F", "ons gumus silver xag"),
    ("XPT/USD", "Ons Platin", "PL=F", "ons platin platinum xpt"),
    ("XPD/USD", "Ons Paladyum", "PA=F", "ons paladyum palladium xpd"),
]

# Spot ons + USD/TRY üzerinden hesaplanan (ve Truncgil Türkiye serbest piyasa API'si ile beslenen) altın/gümüş çeşitleri
# (symbol, display_name, base_metal_symbol, pure_gram_factor, aliases, truncgil_key)
DERIVED_METALS = [
    ("GAU/TRY", "Gram Altın", "XAU/USD", 1.0, "gram altin has altin 24 ayar altin", "GRA"),
    ("HAS/TRY", "Gram Has Altın", "XAU/USD", 1.0, "has altin kulce gram", "HAS"),
    ("22AYAR", "22 Ayar Bilezik (gr)", "XAU/USD", 0.916, "22 ayar bilezik altin gram", "YIA"),
    ("CEYREK", "Çeyrek Altın", "XAU/USD", 1.6065, "ceyrek altin ziynet", "CEYREKALTIN"),
    ("YARIM", "Yarım Altın", "XAU/USD", 3.213, "yarim altin ziynet", "YARIMALTIN"),
    ("TAM", "Tam Altın", "XAU/USD", 6.426, "tam altin ziynet", "TAMALTIN"),
    ("ATA", "Cumhuriyet (Ata) Altın", "XAU/USD", 6.615, "cumhuriyet ata altin", "CUMHURIYETALTINI"),
    ("GAG/TRY", "Gram Gümüş", "XAG/USD", 1.0, "gram gumus silver", "GUMUS"),
]

# Endeksler (BIST + Global Yabancı Borsalar)
INDEX_LIST = [
    ("XU100", "BIST 100 Endeksi", "XU100.IS", "bist 100 endeks borsa istanbul xu100", "tr"),
    ("XU030", "BIST 30 Endeksi", "XU030.IS", "bist 30 endeks borsa istanbul xu030", "tr"),
    ("SPX", "S&P 500", "^GSPC", "s&p 500 sp500 abd endeks yabanci", "abd"),
    ("NDX", "NASDAQ Composite", "^IXIC", "nasdaq abd teknoloji endeks yabanci", "abd"),
    ("DJI", "Dow Jones", "^DJI", "dow jones abd endeks yabanci", "abd"),
    ("DAX", "DAX 40 (Almanya)", "^GDAXI", "dax almanya avrupa endeks yabanci", "avrupa"),
    ("FTSE", "FTSE 100 (İngiltere)", "^FTSE", "ftse ingiltere londra avrupa endeks yabanci", "avrupa"),
    ("CAC40", "CAC 40 (Fransa)", "^FCHI", "cac fransa paris avrupa endeks yabanci", "avrupa"),
    ("STOXX50", "Euro Stoxx 50", "^STOXX50E", "euro stoxx avrupa endeks yabanci", "avrupa"),
    ("N225", "Nikkei 225 (Japonya)", "^N225", "nikkei japonya asya tokyo endeks yabanci", "asya"),
    ("HSI", "Hang Seng (Hong Kong)", "^HSI", "hang seng hong kong cin asya endeks yabanci", "asya"),
    ("VIX", "VIX Korku Endeksi", "^VIX", "vix korku oynaklik abd endeks yabanci", "abd"),
]

# Popüler ABD hisseleri (S&P 500 & Nasdaq öne çıkan 50 lider)
US_STOCK_LIST = [
    ("AAPL", "Apple", "AAPL", "apple iphone teknoloji abd yabanci"),
    ("MSFT", "Microsoft", "MSFT", "microsoft windows ai abd yabanci"),
    ("NVDA", "Nvidia", "NVDA", "nvidia ekran karti yapay zeka ai abd yabanci"),
    ("AMZN", "Amazon", "AMZN", "amazon eticaret bulut abd yabanci"),
    ("GOOGL", "Alphabet (Google)", "GOOGL", "google alphabet arama ai abd yabanci"),
    ("META", "Meta (Facebook)", "META", "meta facebook instagram whatsapp abd yabanci"),
    ("TSLA", "Tesla", "TSLA", "tesla elektrikli araba elon abd yabanci"),
    ("BRK-B", "Berkshire Hathaway", "BRK-B", "berkshire warren buffett abd yabanci"),
    ("AMD", "AMD", "AMD", "amd islemci cip abd yabanci"),
    ("NFLX", "Netflix", "NFLX", "netflix dizi film abd yabanci"),
    ("AVGO", "Broadcom", "AVGO", "broadcom cip yariletken abd yabanci"),
    ("PLTR", "Palantir", "PLTR", "palantir yapay zeka ai abd yabanci"),
    ("JPM", "JPMorgan Chase", "JPM", "jpmorgan banka finans abd yabanci"),
    ("V", "Visa", "V", "visa odeme kart finans abd yabanci"),
    ("MA", "Mastercard", "MA", "mastercard odeme kart finans abd yabanci"),
    ("LLY", "Eli Lilly", "LLY", "eli lilly ilac saglik abd yabanci"),
    ("UNH", "UnitedHealth", "UNH", "unitedhealth saglik sigorta abd yabanci"),
    ("JNJ", "Johnson & Johnson", "JNJ", "johnson ilac saglik abd yabanci"),
    ("WMT", "Walmart", "WMT", "walmart perakende market abd yabanci"),
    ("COST", "Costco", "COST", "costco perakende market abd yabanci"),
    ("HD", "Home Depot", "HD", "home depot yapi market abd yabanci"),
    ("PG", "Procter & Gamble", "PG", "procter gamble tuketim abd yabanci"),
    ("KO", "Coca-Cola", "KO", "coca cola icecek abd yabanci"),
    ("PEP", "PepsiCo", "PEP", "pepsi icecek gida abd yabanci"),
    ("XOM", "ExxonMobil", "XOM", "exxon petrol enerji abd yabanci"),
    ("CVX", "Chevron", "CVX", "chevron petrol enerji abd yabanci"),
    ("BAC", "Bank of America", "BAC", "bank of america banka abd yabanci"),
    ("WFC", "Wells Fargo", "WFC", "wells fargo banka abd yabanci"),
    ("GS", "Goldman Sachs", "GS", "goldman sachs yatirim banka abd yabanci"),
    ("INTC", "Intel", "INTC", "intel islemci cip abd yabanci"),
    ("QCOM", "Qualcomm", "QCOM", "qualcomm cip mobil abd yabanci"),
    ("MU", "Micron Technology", "MU", "micron bellek cip abd yabanci"),
    ("ORCL", "Oracle", "ORCL", "oracle veritabani bulut abd yabanci"),
    ("CRM", "Salesforce", "CRM", "salesforce crm yazilim abd yabanci"),
    ("ADBE", "Adobe", "ADBE", "adobe photoshop yazilim abd yabanci"),
    ("NOW", "ServiceNow", "NOW", "servicenow yazilim ai abd yabanci"),
    ("IBM", "IBM", "IBM", "ibm teknoloji ai bulut abd yabanci"),
    ("CSCO", "Cisco Systems", "CSCO", "cisco ag network teknoloji abd yabanci"),
    ("DIS", "Walt Disney", "DIS", "disney medya eglence abd yabanci"),
    ("MCD", "McDonald's", "MCD", "mcdonalds fast food restoran abd yabanci"),
    ("NKE", "Nike", "NKE", "nike spor ayakkabi giyim abd yabanci"),
    ("SBUX", "Starbucks", "SBUX", "starbucks kahve restoran abd yabanci"),
    ("UBER", "Uber", "UBER", "uber ulasim teknoloji abd yabanci"),
    ("ABNB", "Airbnb", "ABNB", "airbnb konaklama turizm abd yabanci"),
    ("SHOP", "Shopify", "SHOP", "shopify eticaret yazilim abd yabanci"),
    ("PANW", "Palo Alto Networks", "PANW", "palo alto siber guvenlik abd yabanci"),
    ("CRWD", "CrowdStrike", "CRWD", "crowdstrike siber guvenlik abd yabanci"),
    ("ARM", "Arm Holdings", "ARM", "arm cip yariletken ai abd yabanci"),
    ("COIN", "Coinbase", "COIN", "coinbase kripto borsa abd yabanci"),
    ("MSTR", "Strategy (MicroStrategy)", "MSTR", "microstrategy strategy btc bitcoin abd yabanci"),
]

# Popüler Avrupa hisseleri (symbol, name, yahoo_ticker, currency, aliases)
EU_STOCK_LIST = [
    ("ASML", "ASML Holding (Hollanda)", "ASML.AS", "EUR", "asml hollanda cip avrupa yabanci"),
    ("LVMH", "LVMH (Fransa)", "MC.PA", "EUR", "lvmh louis vuitton luks fransa avrupa yabanci"),
    ("SAP", "SAP SE (Almanya)", "SAP.DE", "EUR", "sap almanya yazilim avrupa yabanci"),
    ("MBG", "Mercedes-Benz (Almanya)", "MBG.DE", "EUR", "mercedes benz almanya otomotiv avrupa yabanci"),
    ("SIE", "Siemens (Almanya)", "SIE.DE", "EUR", "siemens almanya sanayi avrupa yabanci"),
    ("NOVO", "Novo Nordisk (Danimarka)", "NOVO-B.CO", "DKK", "novo nordisk ozempic ilac danimarka avrupa yabanci"),
    ("AZN", "AstraZeneca (İngiltere)", "AZN.L", "GBP", "astrazeneca ingiltere ilac avrupa yabanci"),
    ("NESN", "Nestlé (İsviçre)", "NESN.SW", "CHF", "nestle isvicre gida avrupa yabanci"),
]

# Popüler Asya hisseleri (ADR veya yerel borsa)
ASIA_STOCK_LIST = [
    ("TSM", "TSMC (Tayvan)", "TSM", "USD", "tsmc tayvan cip yariletken asya yabanci"),
    ("TM", "Toyota (Japonya)", "TM", "USD", "toyota japonya otomotiv asya yabanci"),
    ("SONY", "Sony (Japonya)", "SONY", "USD", "sony japonya playstation elektronik asya yabanci"),
    ("BABA", "Alibaba (Çin)", "BABA", "USD", "alibaba cin eticaret asya yabanci"),
    ("PDD", "PDD Holdings / Temu (Çin)", "PDD", "USD", "pdd temu cin eticaret asya yabanci"),
    ("005930", "Samsung Electronics (Kore)", "005930.KS", "KRW", "samsung kore teknoloji telefon asya yabanci"),
]

# UI filtre butonlarının sırası ve görünen etiketleri
FILTER_TABS = [
    {"id": "all", "label": "Tümü", "placeholder": "Tüm piyasalarda ara (örn: Tüpraş, Bitcoin, Gram Altın)..."},
    {"id": "bist30", "label": "BIST 30", "placeholder": "BIST 30 içinde ara (örn: Tüpraş, THYAO, Aselsan)..."},
    {"id": "bist100", "label": "BIST 100", "placeholder": "BIST 100 içinde ara (örn: Tüpraş, EREGL, Arçelik)..."},
    {"id": "coin", "label": "Coin", "placeholder": "Coin içinde ara (örn: Bitcoin, ETH, Solana)..."},
    {"id": "altin", "label": "Altın & Maden", "placeholder": "Altın & Maden içinde ara (örn: Gram, Çeyrek, Ons)..."},
    {"id": "doviz", "label": "Döviz", "placeholder": "Döviz içinde ara (örn: Dolar, Euro, Sterlin)..."},
    {"id": "abd", "label": "ABD Hisseleri", "placeholder": "ABD hisselerinde ara (örn: Apple, Nvidia, Tesla)..."},
    {"id": "yabanci", "label": "Yabancı Borsa", "placeholder": "Yabancı borsalarda ara (örn: Nvidia, ASML, Toyota, Samsung)..."},
    {"id": "endeks", "label": "Endeksler", "placeholder": "Endekslerde ara (örn: BIST 100, S&P, NASDAQ)..."},
]


def build_catalog():
    """Tüm varlıkların kategori ilişkili sözlük listesini döndürür."""
    items = []

    for sym, name, ticker, aliases in BIST30_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["bist30", "bist100"],
            "primary_category": "bist30",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": "TRY",
            "aliases": f"{aliases} bist 30 bist30 bist 100 bist100 hisse borsa",
        })

    for sym, name, ticker, aliases in BIST100_EXTRA_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["bist100"],
            "primary_category": "bist100",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": "TRY",
            "aliases": f"{aliases} bist 100 bist100 hisse borsa",
        })

    for sym, name, pair, aliases in COIN_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["coin"],
            "primary_category": "coin",
            "source": "binance",
            "source_symbol": pair,
            "currency": "USD",
            "aliases": f"{aliases} crypto coin kripto",
        })

    for sym, name, ticker, aliases in FX_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["doviz"],
            "primary_category": "doviz",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": "USD" if sym == "EUR/USD" else "TRY",
            "aliases": aliases,
        })

    for sym, name, ticker, aliases in FX_CROSS_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["doviz"],
            "primary_category": "doviz",
            "source": "yahoo_cross",
            "source_symbol": ticker,
            "currency": "TRY",
            "aliases": aliases,
        })

    for sym, name, ticker, aliases in METAL_SOURCE_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["altin"],
            "primary_category": "altin",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": "USD",
            "aliases": f"{aliases} maden emtia",
        })

    for sym, name, base_sym, factor, aliases, truncgil_key in DERIVED_METALS:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["altin"],
            "primary_category": "altin",
            "source": "truncgil",
            "source_symbol": truncgil_key or f"{base_sym}*{factor}",
            "currency": "TRY",
            "aliases": f"{aliases} altin maden emtia",
        })

    for sym, name, ticker, aliases, region in INDEX_LIST:
        cats = ["endeks"]
        if region != "tr":
            cats.append("yabanci")
            cats.append(f"yb_{region}")
            cats.append("yb_endeks")
        items.append({
            "symbol": sym,
            "name": name,
            "categories": cats,
            "primary_category": "endeks",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": "TRY" if ticker.endswith(".IS") else "PTS",
            "aliases": aliases,
        })

    for sym, name, ticker, aliases in US_STOCK_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["abd", "yabanci", "yb_abd"],
            "primary_category": "abd",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": "USD",
            "aliases": f"{aliases} hisse nasdaq nyse",
        })

    for sym, name, ticker, curr, aliases in EU_STOCK_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["yabanci", "yb_avrupa"],
            "primary_category": "yabanci",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": curr,
            "aliases": f"{aliases} hisse borsa",
        })

    for sym, name, ticker, curr, aliases in ASIA_STOCK_LIST:
        items.append({
            "symbol": sym,
            "name": name,
            "categories": ["yabanci", "yb_asya"],
            "primary_category": "yabanci",
            "source": "yahoo",
            "source_symbol": ticker,
            "currency": curr,
            "aliases": f"{aliases} hisse borsa",
        })

    return items
