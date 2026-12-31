# Piyasa

Windows için fiyat izleme ve portföy takibi uygulaması.

## Windows’ta çalıştırma

```powershell
python -m pip install -r requirements.txt
python main.py
```

## İzleme listesindeki günlük değişim

Günlük yüzde, `(son fiyat − önceki kapanış) / önceki kapanış × 100` formülüyle hesaplanır. Widget'ta yüzde üzerine geldiğinizde kullanılan kapanış fiyatını görebilirsiniz. Mini grafiğin süresi çizgiyi ve çizginin rengini belirler. Günlük yüzde sabit bir referansa dayanır. Portföydeki K/Z oranı alış maliyetini, grafik ve istatistiklerdeki dönem değişimi seçili aralığı kullanır.

- Hisse ve döviz için Yahoo Finance'ın ilgili sembole ait önceki kapanışı kullanılır. Gram altın için kaynak, mevcut `GC=F` vadeli altın fiyatıdır. Gram TL karşılaştırmasında hem onsun hem USD/TRY'nin kendi önceki kapanışı kullanılır. Sağlayıcıların gün sonu saatleri farklı olabilir.
- Spot gümüş için New York saatiyle 17.00 kapanışı esas alınır. Uygulama 17.00–18.00 arasındaki işlem molasında kaydedilmiş son XAG fiyatını arar. Hafta sonu, 1 Ocak ve 25 Aralık hesaba katılır. Özel seanslar ve diğer tatiller farklılık gösterebilir. Vadeli gümüş grafiği günlük yüzdeye kaynak olmaz.
- Kapanış kaydı eksikse isteğe bağlı olarak [Gold API](https://gold-api.com/faqs) hesabınızın ücretsiz anahtarını Windows kullanıcı ortam değişkeni `PIYASA_GOLD_API_KEY` olarak tanımlayıp Piyasa'yı yeniden açabilirsiniz. Uygulama geçmiş kapanışı yalnızca yerel kayıt yoksa sorgular. Anahtarı kaynak koda veya depoya eklemeyin.
- Karşılaştırma için yeterli veri yoksa veya kur eskiyse `--` görünür. Çevrimdışıyken son kayıtlı fiyat ve ona ait kapanış birlikte korunur.

## Proje yapısı

| Konum | İçerik |
| --- | --- |
| `main.py` | Uygulama giriş noktası |
| `piyasa/widget.py` | Masaüstü widget’ı ve uygulama akışı |
| `piyasa/market/` | Fiyat verisi, izleme listesi ve SQLite fiyat geçmişi |
| `piyasa/portfolio/` | İşlem kayıtları, yedekleme ve portföy hesapları |
| `piyasa/ui/` | Tkinter pencereleri, bileşenler ve grafik çizimi |
| `piyasa/windows.py` | Windows başlangıç kaydı ve uygulama güncellemeleri |
| `piyasa/assets/` | Uygulama varlıkları |
| `tests/`, `installer/`, `docs/` | Testler, Windows kurucusu ve arayüz prototipi |

Kaynak koddan çalıştırıldığında uygulama verileri proje kökünde tutulur. Kurulu sürüm mevcut kurulumun `_internal` dizinini kullanır. İşlem kayıtları, ayarlar ve fiyat önbelleği Git dışında tutulur.

## Testler

```powershell
python -B -m unittest discover -s tests
```

Tkinter arayüz testleri etkileşimli bir Windows masaüstü gerektirir.
