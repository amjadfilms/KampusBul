// Aynı dosya hem sayfada hem servis çalışanında kullanılır.
if (typeof window === "undefined") {
  self.addEventListener("install", e => e.waitUntil(self.skipWaiting()));
  self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
  self.addEventListener("push", e => e.waitUntil(self.registration.showNotification("KampüsBul", {
    body: "Yeni bildirimin var. Görmek için dokun.", icon: "/simge/192.png", tag: "kampus"
  })));
  self.addEventListener("notificationclick", e => {
    e.notification.close();
    e.waitUntil(self.clients.openWindow("/bildirimler"));
  });
  self.addEventListener("fetch", e => {
    if(e.request.mode === "navigate" && e.request.method === "GET")
      e.respondWith(fetch(e.request).catch(() => new Response("Bağlantı yok. İnternete bağlanıp tekrar deneyin.", {headers:{"Content-Type":"text/plain; charset=utf-8"}})));
  });
} else {
  const el = id => document.getElementById(id);
  const worker = "serviceWorker" in navigator ? navigator.serviceWorker.register("/mobil.js").catch(()=>null) : null;
  window.addEventListener("beforeinstallprompt", e => {
    if (!el("install")) return;
    e.preventDefault();
    el("install").hidden = false;
    el("install").onclick = async () => {await e.prompt(); el("install").hidden=true;};
  });
  if (el("share")) el("share").onclick = async e => {
    const {url,text}=e.currentTarget.dataset;
    try {
      if(navigator.share) await navigator.share({url,text});
      else {await navigator.clipboard.writeText(url); el("share").textContent="Bağlantı kopyalandı";}
    } catch(err) {if(err.name!=="AbortError") el("share").textContent="Bağlantıyı yukarıdan kopyala";}
  };
  async function setPush(enable) {
    const status=el("status");
    try {
      if(!worker || !("PushManager" in window) || !("Notification" in window)) {
        status.textContent="Bildirimler desteklenmiyor. HTTPS ve ana ekran uygulamasını kontrol et."; return;
      }
      if(enable && await Notification.requestPermission() !== "granted") {
        status.textContent="Bildirim izni verilmedi."; return;
      }
      if (!await worker) throw Error();
      const manager=(await navigator.serviceWorker.ready).pushManager;
      let sub=await manager.getSubscription();
      if(enable && !sub) sub=await manager.subscribe({userVisibleOnly:true,applicationServerKey:el("push").dataset.key});
      if(sub) {
        const response=await fetch("/cihaz",{method:"POST",body:new URLSearchParams({
          csrf:document.querySelector('input[name=csrf]').value,subscription:JSON.stringify(sub),remove:enable?"":"1"
        })});
        if(response.status!==204) throw Error();
        if(!enable) await sub.unsubscribe();
      }
      status.textContent=enable?"Bu cihazda bildirimler açık.":"Bu cihazda bildirimler kapalı.";
    } catch {status.textContent="İşlem tamamlanamadı. Bağlantını ve tarayıcı izinlerini kontrol et.";}
  }
  if(el("push")) {
    el("push").onclick=()=>setPush(true);
    el("disable").onclick=()=>setPush(false);
  }
}

if(typeof document!=="undefined"){
  const copy=document.getElementById("copy-link");
  if(copy)copy.onclick=async()=>{
    const input=document.getElementById("share-url");
    try{await navigator.clipboard.writeText(input.value);copy.textContent="Kopyalandı";}
    catch{input.select();copy.textContent="Seçili adresi kopyala";}
  };
}
