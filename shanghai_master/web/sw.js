/* 상하이마스터 — offline-first service worker (cache first) */
const CACHE_NAME = 'shanghai-master-v1.1.0-40b6fc28e8';
const PRECACHE = ["./", "./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png", "./icon-maskable-512.png", "./apple-touch-icon.png", "./audio/ex_cn_q_ban_2.mp4", "./audio/ex_cn_q_bing3_2.mp4", "./audio/ex_cn_q_bing_2.mp4", "./audio/ex_cn_q_cai_1.mp4", "./audio/ex_cn_q_cai_2.mp4", "./audio/ex_cn_q_cong_2.mp4", "./audio/ex_cn_q_cu_2.mp4", "./audio/ex_cn_q_cui_1.mp4", "./audio/ex_cn_q_cui_2.mp4", "./audio/ex_cn_q_dou_2.mp4", "./audio/ex_cn_q_dun_1.mp4", "./audio/ex_cn_q_dun_2.mp4", "./audio/ex_cn_q_fan_2.mp4", "./audio/ex_cn_q_fu_2.mp4", "./audio/ex_cn_q_gu_1.mp4", "./audio/ex_cn_q_gu_2.mp4", "./audio/ex_cn_q_jiang1_1.mp4", "./audio/ex_cn_q_jiang1_2.mp4", "./audio/ex_cn_q_jiang4_2.mp4", "./audio/ex_cn_q_jiao3_2.mp4", "./audio/ex_cn_q_jiao_1.mp4", "./audio/ex_cn_q_jiao_2.mp4", "./audio/ex_cn_q_lu_1.mp4", "./audio/ex_cn_q_lu_2.mp4", "./audio/ex_cn_q_men_1.mp4", "./audio/ex_cn_q_men_2.mp4", "./audio/ex_cn_q_nai_2.mp4", "./audio/ex_cn_q_nen_1.mp4", "./audio/ex_cn_q_nen_2.mp4", "./audio/ex_cn_q_niu_2.mp4", "./audio/ex_cn_q_pig_1.mp4", "./audio/ex_cn_q_pig_2.mp4", "./audio/ex_cn_q_sun_1.mp4", "./audio/ex_cn_q_sun_2.mp4", "./audio/ex_cn_q_tang2_2.mp4", "./audio/ex_cn_q_tang4_1.mp4", "./audio/ex_cn_q_tang4_2.mp4", "./audio/ex_cn_q_tian_1.mp4", "./audio/ex_cn_q_tian_2.mp4", "./audio/ex_cn_q_xian1_2.mp4", "./audio/ex_cn_q_xian_1.mp4", "./audio/ex_cn_q_xian_2.mp4", "./audio/ex_cn_q_xie_2.mp4", "./audio/ex_cn_q_ya_2.mp4", "./audio/ex_cn_q_zha_1.mp4", "./audio/ex_cn_q_zha_2.mp4", "./audio/ex_cn_q_zheng_1.mp4", "./audio/ex_cn_q_zheng_2.mp4", "./audio/ex_cn_q_zhou_2.mp4", "./audio/ex_cn_q_zhu_1.mp4", "./audio/ex_cn_q_zhu_2.mp4", "./audio/m_beef_roll.mp4", "./audio/m_chashaobao.mp4", "./audio/m_chicken_wing.mp4", "./audio/m_congyoubanmian.mp4", "./audio/m_corn.mp4", "./audio/m_crayfish_13.mp4", "./audio/m_crayfish_garlic.mp4", "./audio/m_crayfish_ice.mp4", "./audio/m_crayfish_mala.mp4", "./audio/m_cucumber.mp4", "./audio/m_dandanmian.mp4", "./audio/m_eggplant.mp4", "./audio/m_eggtart.mp4", "./audio/m_fanqiechaodan.mp4", "./audio/m_fish_garlic.mp4", "./audio/m_fish_spicy.mp4", "./audio/m_friedrice.mp4", "./audio/m_hongmichang.mp4", "./audio/m_hongshaorou.mp4", "./audio/m_hotpot_clear.mp4", "./audio/m_hotpot_half.mp4", "./audio/m_hotpot_mala.mp4", "./audio/m_huiguorou.mp4", "./audio/m_jianbing.mp4", "./audio/m_jingjiang.mp4", "./audio/m_kaoyangrouchuan.mp4", "./audio/m_kungpao.mp4", "./audio/m_lamb_roll.mp4", "./audio/m_liushabao.mp4", "./audio/m_mapo.mp4", "./audio/m_milktea.mp4", "./audio/m_nuomiji.mp4", "./audio/m_peking_duck.mp4", "./audio/m_plum_juice.mp4", "./audio/m_scallop.mp4", "./audio/m_shaomai.mp4", "./audio/m_shengjianbao.mp4", "./audio/m_shrimp_paste.mp4", "./audio/m_suanlatang.mp4", "./audio/m_tangculiji.mp4", "./audio/m_tingzaizhou.mp4", "./audio/m_xiagjiao.mp4", "./audio/m_xlb_crab.mp4", "./audio/m_xlb_pork.mp4", "./audio/m_yangzhouchaofan.mp4", "./audio/m_yuxiangrousi.mp4", "./audio/ph_didi_here.mp4", "./audio/ph_didi_plate.mp4", "./audio/ph_didi_wait.mp4", "./audio/ph_emg_ambulance.mp4", "./audio/ph_emg_help.mp4", "./audio/ph_emg_hospital.mp4", "./audio/ph_emg_passport.mp4", "./audio/ph_emg_sick.mp4", "./audio/ph_hotel_booking.mp4", "./audio/ph_hotel_breakfast.mp4", "./audio/ph_hotel_checkin.mp4", "./audio/ph_hotel_checkout.mp4", "./audio/ph_hotel_hotwater.mp4", "./audio/ph_hotel_latecheckout.mp4", "./audio/ph_hotel_luggage.mp4", "./audio/ph_hotel_taxi.mp4", "./audio/ph_hotel_wifi.mp4", "./audio/ph_metro_exchange.mp4", "./audio/ph_metro_exit.mp4", "./audio/ph_metro_last.mp4", "./audio/ph_metro_line.mp4", "./audio/ph_metro_recharge.mp4", "./audio/ph_metro_station.mp4", "./audio/ph_pay_alipay.mp4", "./audio/ph_pay_bill.mp4", "./audio/ph_pay_card.mp4", "./audio/ph_pay_receipt.mp4", "./audio/ph_pay_wechat.mp4", "./audio/ph_rest_cilantro.mp4", "./audio/ph_rest_menu.mp4", "./audio/ph_rest_mild.mp4", "./audio/ph_rest_spicy.mp4", "./audio/ph_rest_two.mp4", "./audio/ph_shop_cheaper.mp4", "./audio/ph_shop_color.mp4", "./audio/ph_shop_price.mp4", "./audio/ph_shop_return.mp4", "./audio/ph_shop_size.mp4", "./audio/ph_shop_taxfree.mp4", "./audio/ph_shop_tryon.mp4", "./audio/ph_trans_addr.mp4", "./audio/ph_trans_airport.mp4", "./audio/ph_trans_nanjing.mp4", "./audio/ph_trans_stop.mp4", "./audio/ph_trans_ticket.mp4", "./audio/q_ban.mp4", "./audio/q_bao.mp4", "./audio/q_bing.mp4", "./audio/q_bing3.mp4", "./audio/q_cai.mp4", "./audio/q_chao.mp4", "./audio/q_cong.mp4", "./audio/q_cu.mp4", "./audio/q_cui.mp4", "./audio/q_dan.mp4", "./audio/q_dou.mp4", "./audio/q_dun.mp4", "./audio/q_fan.mp4", "./audio/q_fen.mp4", "./audio/q_fu.mp4", "./audio/q_garlic.mp4", "./audio/q_gu.mp4", "./audio/q_ji.mp4", "./audio/q_jian.mp4", "./audio/q_jiang1.mp4", "./audio/q_jiang4.mp4", "./audio/q_jiao.mp4", "./audio/q_jiao3.mp4", "./audio/q_kao.mp4", "./audio/q_la.mp4", "./audio/q_lu.mp4", "./audio/q_ma.mp4", "./audio/q_men.mp4", "./audio/q_mi.mp4", "./audio/q_mian.mp4", "./audio/q_nai.mp4", "./audio/q_nen.mp4", "./audio/q_niu.mp4", "./audio/q_pig.mp4", "./audio/q_rou.mp4", "./audio/q_shao.mp4", "./audio/q_suan.mp4", "./audio/q_sun.mp4", "./audio/q_tang.mp4", "./audio/q_tang2.mp4", "./audio/q_tang4.mp4", "./audio/q_tian.mp4", "./audio/q_xia.mp4", "./audio/q_xian.mp4", "./audio/q_xian1.mp4", "./audio/q_xiang.mp4", "./audio/q_xie.mp4", "./audio/q_ya.mp4", "./audio/q_yang.mp4", "./audio/q_yu.mp4", "./audio/q_zha.mp4", "./audio/q_zheng.mp4", "./audio/q_zhou.mp4", "./audio/q_zhu.mp4"];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
        return res;
      }).catch(() => caches.match('./index.html'));
    })
  );
});
