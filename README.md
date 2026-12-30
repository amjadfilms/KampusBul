# KampüsBul

Python 3.12 ve SQLite ile çalışan yerel kampüs kayıp eşya uygulaması. Arayüz Python içinde Dominate ile oluşturulur. Harici yapay zekâ servisi veya API anahtarı gerekmez.

## Visual Studio

KampusBul.sln dosyasını açın. Çözüm Gezgini için Ctrl+Alt+L kullanın. Başlangıç dosyası baslat.py, Python ortamı .venv klasörüdür. Ctrl+F5 ile çalıştırın. Değişiklikleri görmek için önceki sunucuyu kapatıp yeniden çalıştırın.

1. database.py içinde student tablosunun num alanı benzersizdir. Aynı numara iki kez kaydedilemez.
2. auth.py içinde /kayit formu adı, numarayı ve parolayı alır. generate_password_hash parolanın tuzlu özetini üretir. INSERT sorgusu değerleri ayrı parametreler olarak alır.
3. /giris numarayı arar. check_password_hash girilen parolayı kayıtlı özetle karşılaştırır. Başarı durumunda session içinde uid saklanır. /cikis oturumu temizler.
4. app.py içinde setup oturumu denetler. new ilanı ekler, home eşleşmeleri gösterir ve inbox mesaj izinlerini denetler.
5. ui.py sayfa tasarımını, vision.py fotoğraf analizini, matching.py puanlamayı içerir.

Kayıt ve giriş adımlarını denemek için auth.py içinde register satırına F9 ile kesme noktası ekleyin. F5 ile başlatın. Formu gönderin, F10 ile satır satır ilerleyin. Gerçek parola veya öğrenci bilgisi göstermeyin.

## Windows PowerShell

Hazır ortamda proje klasöründen çalıştırın.

    .\.venv\Scripts\python.exe app.py

Yeni bir bilgisayarda önce Python 3.12 ile ortamı kurun.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe app.py

http://127.0.0.1:5051 adresini açın. Sunucuyu durdurmak için Ctrl+C kullanın. Yeniden başlatıldığında oturumlar kapanır, kayıtlar kalır.

## Deneme

1. Normal ve gizli pencerede farklı öğrenci numaralarıyla iki hesap oluşturun. Deneme verileri kullanın.
2. İlk hesapta “Eşyamı kaybettim” ile mavi sırt çantası ilanı açın. İkinci hesapta “Eşya buldum” ile aynı kategoride, yakın zamanda bulunan çantanın fotoğrafını yükleyin.
3. İki ana sayfayı yenileyin. Kayıp sahibi eşleşmeden veya “Tüm ilanlar” üzerinden gizli bir ayrıntıyla talep gönderebilir.
4. Bulan kişi “Talepler ve mesajlar” bölümünde kanıtı değerlendirir. Onaydan sonra taraflar yazışabilir. Kayıp sahibi teslimi doğrulayınca iki ilan kapanır.
5. Otomatik test için .\.venv\Scripts\python.exe -m unittest çalıştırın.

## Eşleştirme

Aynı kategorideki karşıt ilanlarda Türkçe karakterleri normalleştiren TF-IDF ve kosinüs benzerliği kullanılır. Bilinmeyen renk veya konum eşleşme sayılmaz. Kategori 18, açıklama ve başlık 39, renk 19, konum 12, zaman yakınlığı 12 puana kadar katkı sağlar. İki fotoğraf varsa bu puanın %65’i alınır. CLIP görsel benzerliği en çok 30, renk histogramı en çok 5 puan ekler. CLIP kosinüs değeri 0,60 ve altında 0, 1 değerinde 30 puan verir. Aradaki değerler doğrusal ölçeklenir. Buluntu zamanı kayıp zamanından 6 saatten fazla önceyse veya puan 42 altındaysa öneri gösterilmez. Puan olasılık değildir.

## Gizlilik ve sınırlar

Uygulama yalnızca yerel bilgisayarda dinler. Üniversite bağlantısı yoktur. Öğrenci numarası beyana dayanır. Parolalar scrypt ile özetlenir. Ad, numara, ilan ve mesaj içerikleri kampus.db içinde şifrelenmeden tutulur. Veritabanını paylaşmayın. Fotoğraflar yeniden kodlanır, ancak görüntü üzerindeki yazılar kalabilir. Metin filtresi tüm kişisel bilgileri yakalayamaz. Kapanan ilanların fotoğrafları silinir, metin ve görüşme geçmişi saklanır. Gerçek kullanımdan önce kurumsal kimlik doğrulaması, HTTPS, deneme sınırları, veri erişim ve saklama politikaları gerekir.

## Görsel tanıma

OpenAI CLIP ViT-B/32, ONNX Runtime ile yerel işlemcide çalışır. İnternet ve API anahtarı gerekmez. Tam görünüm ve merkezdeki yarı genişlikte, yarı yükseklikteki kesit ayrı ayrı 224 × 224 piksele ölçeklenir. İki CLIP vektörünün toplamı birim uzunluğa getirilir. 512 bileşenli vektör hem fotoğrafları hem de önceden hesaplanmış sınıf açıklamalarını karşılaştırmak için kullanılır. Sınıf önerisi ilan kategorisini değiştirmez. Birden fazla nesne, uzak çekim ve alışılmadık açılar hataya yol açabilir. Aynı fotoğraf sahipliği kanıtlamaz. Eski ilanlar ilk istekte işlenir. Kapatma işlemi fotoğrafı ve vektörü kaldırır.

Model kaynağı https://huggingface.co/Xenova/clip-vit-base-patch32 (onnx/vision_model_quantized.onnx dosyası model/vision.onnx olarak paketlendi). Lisans model/LICENSE.txt içindedir. model/labels.npz hazırdır. Etiketleri yeniden üretmek için aynı kaynaktaki tokenizer.json ile onnx/text_model_quantized.onnx dosyalarını .tools/tokenizer.json ve .tools/text.onnx olarak kaydedin, tokenizers==0.21.4 kurup python -m tools.prepare_labels komutunu çalıştırın.


## Klasörler

- tests/ altında kayıt, yetki, eşleştirme, şema geçişi ve görsel testleri bulunur.
- tools/ altındaki yardımcılar uygulamayı çalıştırmak için gerekli değildir.
- Fotograflar/ dizinindeki yedi örnek görselden raporu yenilemek için proje klasöründe aşağıdaki komutu çalıştırın.

    .\.venv\Scripts\python.exe -m tools.report

Fotograf-Testi.html dosyası 21 çifti gösterir. Bu küçük örnek grubu gerçek kullanımdaki doğruluk oranını ölçmez.

## Mobil sürüm ve paylaşım

- /pano giriş gerektirmeyen duyuru sayfasıdır. İlanlarım → Kampüs panosu ve paylaşım bölümünde bölge seçin. Yayınlama isteğe bağlıdır. Kapatma ve yayından kaldırma bağlantıyı geçersiz kılar.
- /bildirimler giriş gerektirir. Eşleşme, talep, karar, mesaj ve teslim olayları burada saklanır. Desteklenen cihazlarda “Bildirimleri aç” seçeneğini kullanın. Ortak cihazda çıkıştan önce “Bu cihazda kapat” seçeneğini kullanın.
- Telefon için güvenilir bir HTTPS alan adı ve bilgisayar dışında da erişilebilen bir sunucu gerekir. baslat.py yerel sunum içindir. Sunucuda kalıcı bir klasör kullanın. HTTPS ters vekilini yerel 5051 portuna yönlendirin. KAMPUS_URL ortam değişkenine alan adını HTTPS ile, yol eklemeden girin. KAMPUS_CONTACT için geçerli mailto: adresi tanımlayın. Ardından app.py çalıştırın. Tek işlem kullanın. Sunucudaki .vapid.pem ve kampus.db dosyalarını koruyun. Kök proje klasörünü statik dosya olarak sunmayın.
- Gerçek yayına geçmeden önce üniversite kimlik doğrulaması, hesap ve talep kısıtları, kötüye kullanım denetimi, abonelik yönetimi ve veri saklama süresi belirlenmelidir.
- Yerel adresle dış paylaşım kapalıdır. Adres yapılandırılınca WhatsApp, Facebook, X, telefon paylaşımı ve karekod görünür. Bağlantıyı paylaşan kullanıcı son gönderimi kendi hesabında yapar.
- Cihaz denemesi için biri normal, diğeri farklı hesaba bağlı iki cihaz kullanın. Birinde bildirimleri açıp kayıp ilanı oluşturun. İkinci cihazda duyuru bağlantısını izleyerek buluntu ilanı ekleyin. İlk cihazda bildirimi ve uygulama kutusunu kontrol edin. Duyuruyu geri çekince eski bağlantı 404 döndürmelidir.
