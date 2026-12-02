const STORAGE_KEY = 'eticaret_sepet';

function getSepet() {
    const sepet = localStorage.getItem(STORAGE_KEY);
    return sepet ? JSON.parse(sepet) : [];
}

function kaydetSepet(sepet) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(sepet));
    sepetSayacGuncelle();
}

function sepetSayacGuncelle() {
    const sepet = getSepet();
    const toplamAdet = sepet.reduce((toplam, item) => toplam + item.adet, 0);
    const sayacElemanlari = document.querySelectorAll('#sepet-sayac');
    sayacElemanlari.forEach(el => {
        el.textContent = toplamAdet;
    });
}

function showToast(mesaj) {
    let toast = document.getElementById('eticaret-toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'eticaret-toast';
        toast.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: #2ecc71;
            color: white;
            padding: 1rem 1.5rem;
            border-radius: 4px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
            z-index: 9999;
            font-weight: 600;
            opacity: 0;
            transition: opacity 0.3s ease;
        `;
        document.body.appendChild(toast);
    }
    toast.textContent = mesaj;
    toast.style.opacity = '1';
    
    setTimeout(() => {
        toast.style.opacity = '0';
    }, 3000);
}

window.sepeteEkle = async function (urun, adet = 1) {
    let sepet = typeof getSepet === "function" ? getSepet() : JSON.parse(localStorage.getItem("eticaret_sepet") || "[]");
    let veri = urun || {};

    // Eksik alan varsa products.json içinden bulup tamamla
    if (!veri.ad || veri.fiyat === undefined || !veri.gorsel) {
        try {
            const res = await fetch("products.json");
            if (res.ok) {
                const liste = await res.json();
                const eslesen = liste.find(p => String(p.id) === String(veri.id));
                if (eslesen) {
                    veri = { ...eslesen, ...veri };
                }
            }
        } catch (_) {}
    }

    const stokLimit = veri.stok !== undefined ? Number(veri.stok) : 99;
    let eklenecekAdet = Math.max(1, Number(adet) || 1);
    const mevcutIndex = sepet.findIndex(item => String(item.id) === String(veri.id));

    if (mevcutIndex > -1) {
        let yeniAdet = (Number(sepet[mevcutIndex].adet) || 0) + eklenecekAdet;
        if (yeniAdet > stokLimit) yeniAdet = stokLimit;
        sepet[mevcutIndex].adet = yeniAdet;
        sepet[mevcutIndex].ad = veri.ad || sepet[mevcutIndex].ad;
        sepet[mevcutIndex].fiyat = veri.fiyat ?? sepet[mevcutIndex].fiyat;
        sepet[mevcutIndex].gorsel = veri.gorsel || sepet[mevcutIndex].gorsel;
        sepet[mevcutIndex].stok = stokLimit;
    } else {
        if (eklenecekAdet > stokLimit) eklenecekAdet = stokLimit;
        sepet.push({
            id: veri.id,
            ad: veri.ad,
            fiyat: Number(veri.fiyat) || 0,
            gorsel: veri.gorsel || "",
            adet: eklenecekAdet,
            stok: stokLimit
        });
    }

    if (typeof kaydetSepet === "function") {
        kaydetSepet(sepet);
    } else {
        localStorage.setItem("eticaret_sepet", JSON.stringify(sepet));
    }

    if (typeof showToast === "function") {
        showToast("Ürün sepete eklendi!");
    }
};
window.adetDegistir = function(id, delta) {
    let sepet = getSepet();
    const index = sepet.findIndex(item => item.id == id);
    
    if (index > -1) {
        sepet[index].adet += delta;
        if (sepet[index].adet > sepet[index].stok) {
            sepet[index].adet = sepet[index].stok;
        }
        if (sepet[index].adet <= 0) {
            sepet.splice(index, 1);
        }
        kaydetSepet(sepet);
        if (typeof sepetiSayfadaGoster === 'function') {
            sepetiSayfadaGoster();
        }
    }
};

window.urunuSil = function(id) {
    let sepet = getSepet();
    sepet = sepet.filter(item => item.id != id);
    kaydetSepet(sepet);
    if (typeof sepetiSayfadaGoster === 'function') {
        sepetiSayfadaGoster();
    }
};

window.sepetiTemizle = function() {
    localStorage.removeItem(STORAGE_KEY);
    sepetSayacGuncelle();
    if (typeof sepetiSayfadaGoster === 'function') {
        sepetiSayfadaGoster();
    }
};

window.toggleCart = function() {
    window.location.href = 'cart.html';
};

document.addEventListener('DOMContentLoaded', () => {
    sepetSayacGuncelle();

    const cartIcons = document.querySelectorAll('.cart-icon');
    cartIcons.forEach(icon => {
        icon.onclick = () => {
            window.location.href = 'cart.html';
        };
    });

    const ekleButonlari = document.querySelectorAll('.sepete-ekle-btn, .btn-sepete-ekle');
    ekleButonlari.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const id = btn.getAttribute('data-id') || '1';
            const ad = btn.getAttribute('data-ad') || 'Standart Ürün';
            const fiyat = parseFloat(btn.getAttribute('data-fiyat')) || 100;
            const gorsel = btn.getAttribute('data-gorsel') || 'https://via.placeholder.com/150';
            const stok = parseInt(btn.getAttribute('data-stok')) || 10;
            
            let adet = 1;
            const inputAdet = document.getElementById('product-quantity');
            if (inputAdet) {
                adet = parseInt(inputAdet.value) || 1;
            }

            window.sepeteEkle({ id, ad, fiyat, gorsel, stok }, adet);
        });
    });
});