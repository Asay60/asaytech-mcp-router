# ASAYTECH Çoklu MCP Yönlendirici

Yerelde çalışan, politikaya bağlı ajan uzmanlığı ve MCP araç planlama aracı. Açık yetenek isteklerini güvenilir araçlara yönlendirir; karar izi ve izin durumunu gösterir; kurgusal yerel veriyle salt okunur akışları sınar. API anahtarı, ücretli model, MCP sunucusu veya internet gerekmez.

[English](README.md) · [Tasarım ve tehdit modeli](docs/design.md)

**Bu sürüm canlı MCP geçidi, LLM, çalışan ajan altyapısı, onay servisi veya güvenlik sandbox'ı değildir. Gerçek MCP çağrısı yapmaz.**

- Dört uzman: araştırmacı, depo inceleme uzmanı, destek analisti, operasyon planlayıcı.
- Beş yetenek: belge arama, issue okuma, destek politikası, stok okuma, onay bekleyen talep açma.
- Altı kurgusal araç, beş sunucu; her araç sunucuyla nitelendirilir.
- Türkçe/İngilizce doğal dil yalnızca uzman önerisine dönüşür. Argüman çıkarmaz veya otomatik işlem yapmaz.
- Açık yetenek listesi, kanonik şema kontrolü, öncelik ve karar izi. Bilinmeyen araçlar reddedilir; eşit öncelikte insan kararı gerekir.
- Harici işlem için onay gerektiğini bildirir; bu sürüm işlemi **hiçbir şekilde** çalıştırmaz.
- Bir adım engelliyse hiçbir mock adımı çalışmaz. Rapor ham argümanları göstermez; plan özeti izin veya imza değildir.

## Hızlı başlangıç (Python 3.11+)

```sh
python -X utf8 router.py discover
python -X utf8 router.py suggest "depo kod incelemesi"
python -X utf8 router.py plan examples/read-request.json
python -X utf8 router.py run examples/read-request.json
python -X utf8 router.py plan examples/approval-request.json
python -X utf8 router.py run examples/approval-request.json
python -X utf8 -m unittest discover -s tests -v
```

Okuma örneği 4 kurgusal sonuç (çıkış 0), onay örneği 0 sonuç (çıkış 2). Gerçek yerel test çıktıları: [okuma](examples/read-result.json), [engellenen](examples/blocked-result.json).

| Durum | Anlam |
|---|---|
| suggested | Uzman önerildi, yetki verilmedi |
| ambiguous / unmatched | Tek uzman belirlenemedi |
| mock_ready | Kurgusal okuma planı hazır |
| needs_clarification | Eşit öncelikli araçlar, insan seçimi gerek |
| approval_required | Harici işlem; bu sürüm çalıştırmaz |
| denied / invalid_input | Politika/girdi/şema/araç kontrolü başarısız |
| completed_mock | Kurgusal okuma tamamlandı |

## Özelleştirme

`fixtures/policy.json` uzman terimleri, yetenek etkisi, argüman şeması, onaylı sunucu-araç eşleşmelerini tanımlar. `fixtures/catalog.json` yerel, MCP biçimine benzer envanterdir; canlı keşif yapılmaz. Araç açıklamaları ve `readOnlyHint` iddiaları yetki vermez. Küçük öncelik sayısı üstündür.

```sh
python router.py --policy POLITIKA --catalog KATALOG plan ISTEK
```

[Hermes/Codex ajan rehberi](skills/asaytech-mcp-router/SKILL.md) yerel planlama için kullanılabilir; hiçbir aracı kurmaz veya bağlamaz.

Sınırlar: politika dosyasını kullanıcı değiştirebilir, gerçek sistem güvenlik sınırı değildir. Düz nesne, zorunlu alanlar, fazladan alan yasağı, sınırlı metin/tam sayı ve mantıksal tipler desteklenir. Gerçek şirket verisi, kimlik bilgisi veya kişisel veri kullanmayın; örnekler kurgusaldır. Canlı bağlantı, model çağrısı ve onay servisi yoktur.

## Kaynak ve lisans

[Awesome LLM Apps / Multi-MCP Agent Router](https://github.com/Shubhamsaboo/awesome-llm-apps/tree/4e7cb56c5d241f000c744a4cbb7246666c8b5f09/mcp_ai_agents/multi_mcp_agent_router), `4e7cb56c5d241f000c744a4cbb7246666c8b5f09` kaynağının uzman yönlendirme fikrinden esinlenen bağımsız ASAYTECH uygulamasıdır. Özgün katkılar: deterministik planlayıcı, açık yetenek politikası, şema/araç doğrulama, karar izi, yerel mock çalıştırma, çift dil dokümantasyon ve testler. Kaynak kodu kopyalanmamıştır; kaynak ayrıca cadre-ai/Agent Forge'dan esinlenir. [NOTICE](NOTICE), [Apache-2.0 lisansı](LICENSE). Kaynak sahiplerinin ASAYTECH'i onayladığı iddia edilmez.
