"""Build Persiana + Telewebion combined playlist."""
import gzip, html, json, os, re, time, urllib.error, urllib.request, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

IRAN_INTL_SITEMAP  = "https://www.iranintl.com/sitemap-videos.xml"
FOX26_SITEMAP_BASE = "https://www.fox26houston.com/sitemap.xml?type=videos"
FOX26_LOGO         = "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-states/us-local/fox-26-kriv-us.png"
NAMAKADE_MOVIES_URL = "https://namakade.com/movies"
ARTE_SITEMAP = "https://www.arte.tv/static/opa_static/sitemap/en_programs.xml"
ARTE_API = "https://api.arte.tv/api/player/v2/config/en"

# user request 2026-07-11: scraped from parsatv.com's #persian channel list -- each page's
# embedded stream URL extracted and verified (200 + #EXTM3U) individually. Channels whose
# link 403'd/404'd (GEM-* family was believed to be behind a Cloudflare-challenged
# pakhshzende.com proxy that no HTTP client can pass -- see GEM_TV_CHANNELS below, this
# turned out to be wrong once a real headless browser was used instead of a plain HTTP
# client; ITC/Grand Sport/Grand Toon/Persiana Sports 1-4 -- still behind that wall;
# Iran TV Israel, Irane Farda, Khatereh TV -- 404; Persiana Rap TV -- bad SSL cert;
# Tapesh Iran -- DNS doesn't resolve) were left out as genuinely dead, not just unlucky.
# 2026-09-09: Telewebion Sport 1-3 were down because telewebion.ir itself is currently
# unreachable (found while checking shayanline/iptv-iran, user noticed their sports
# channels weren't geo-coded and asked what they'd done differently) -- telewebion.net
# is the same CDN nodes, same content, and works fine; swapped the domain below.
# ponytail: Channel One/Ekran Movies/T2 America/T2 International/T2 Movies/PMC (primary)
# removed 2026-09-05 -- all routed through onetv.app, either directly or via the
# spf-onetv-9i4j.cfallinone.workers.dev proxy, and that whole worker domain now NXDOMAINs
# (deleted by whoever ran it) while onetv.app itself 403s any direct/unproxied request.
# T2 TV (different host, t2hls.wns.live) and PMC Royale/PMC (Backup) (different hosts)
# are unaffected and still work.
PARSATV_IRAN_EXTRA = [
    ("4U TV", "https://www.parsatv.com/index_files/channels/4u.png", "https://hls.4utv.live/hls/stream.m3u8"),
    ("Alternative Shorai TV", "https://www.parsatv.com/index_files/channels/alternativeshoraitv.jpg", "https://hlspackager.akamaized.net/live/DB/ALTERNATIVE_SHORAI_TV/HLS/ALTERNATIVE_SHORAI_TV.m3u8"),
    ("Avang TV", "https://www.parsatv.com/index_files/channels/avang.png", "https://hls.avang.live/hls/stream.m3u8"),
    ("Ayeneh TV", "https://www.parsatv.com/index_files/channels/ayenehtv.png", "https://spf-ayeneh.cfallinone.workers.dev/?url=https://2nbyjjx7y53k-hls-live.5centscdn.com/cls040318/b0d2763968fd0bdd2dc0d44ba2abf9ce.sdp/playlist.m3u8"),
    ("Cinex", "https://www.parsatv.com/index_files/channels/cinex.png", "https://gcinemahls.wns.live/hls/stream.m3u8"),
    ("Derakhte Zendegi", "https://www.parsatv.com/index_files/channels/derakhtezendegi.jpg", "https://derakhtzhls.wns.live/hls/stream.m3u8"),
    ("Didgah TV", "https://www.parsatv.com/index_files/channels/didgahtv.png", "https://media.streambrothers.com:1936/8276/8276/playlist.m3u8"),
    ("Erfan Halgheh", "https://www.parsatv.com/index_files/channels/erfanhalgheh.png", "https://hls.erfanhalgheh.live/hls/stream.m3u8"),
    ("Ganje Hozoor", "https://www.parsatv.com/index_files/channels/ganjehozoor.png", "https://media.parvizshahbazi.com/ganjehozour/Main_tv/playlist.m3u8"),
    ("GordAfarid TV", "https://www.parsatv.com/index_files/channels/gordafaridtv.jpg", "https://gatvhls.wns.live/hls/stream.m3u8"),
    ("High Vision", "https://www.parsatv.com/index_files/channels/highvision.jpg", "https://streamer1.connectto.com/HIGHVISION_WEB_1205/playlist.m3u8"),
    ("ICC TV", "https://www.parsatv.com/index_files/channels/icc.png", "https://icchls.wns.live/hls/stream.m3u8"),
    ("Iran Aryaee", "https://www.parsatv.com/index_files/channels/iranearyaee.jpg", "https://iranaryai.pahlavi.shop/iranearyaeesd/index.m3u8"),
    ("Iran Independent TV", "https://www.parsatv.com/index_files/channels/iranindependent.jpg", "https://mediamtx.elitelatrade.com/live/stream/main_stream.m3u8"),
    ("Iran National Revolution TV", "https://www.parsatv.com/index_files/channels/revolutiontv.jpg", "https://hls.irannrtv.live/hls/stream.m3u8"),
    ("Iran Wire TV", "https://www.parsatv.com/index_files/channels/iranwiretv.png", "https://irwhls.wns.live/hls/stream.m3u8"),
    ("Jahan Nama TV", "https://www.parsatv.com/index_files/channels/jahannama.jpg", "https://stream01.gaplication.com/hls/jahannamatvlive/index.m3u8"),
    ("Maah TV", "https://www.parsatv.com/index_files/channels/maahtv.jpg", "https://hls.maahtv.live/hls/stream.m3u8"),
    ("Nahade Azadi", "https://www.parsatv.com/index_files/channels/nahadeazadi.jpg", "https://livestream.5centscdn.com/nahadeazadi/14a66ff6dca989d3a2eb0dc8cdb50892.sdp/chunks.m3u8"),
    ("Net TV", "https://www.parsatv.com/index_files/channels/nettv.png", "https://nethls.wns.live/hls/stream.m3u8"),
    ("Novin TV", "https://www.parsatv.com/index_files/channels/novintv.png", "https://stream.novin.live/hls/playlist.m3u8"),
    ("Omid Javedan", "https://www.parsatv.com/index_files/channels/omidjavedan.png", "https://livestream.5centscdn.com/pwocchurchweb1/cebac1e921182acff008ab1222f0c916.sdp/playlist.m3u8"),
    ("Omid e Iran", "https://www.parsatv.com/index_files/channels/omideiran.png", "https://oitnhls.wns.live/hls/stream.m3u8"),
    ("Payam Javan TV", "https://www.parsatv.com/index_files/channels/payamjavan.jpg", "https://uni01rtmp.tulix.tv/kensecure/pjtv.stream/playlist.m3u8"),
    ("Payame Aramesh", "https://www.parsatv.com/index_files/channels/payamearamesh.png", "https://hls.keshishhamid.live/hls/stream.m3u8"),
    ("Persiana Science", "https://www.parsatv.com/index_files/channels/persianascience.png", "https://scihls.persiana.live/hls/stream.m3u8"),
    ("Persiana One", "https://www.parsatv.com/index_files/channels/persianaone.png", "https://onehls.persiana.live/hls/stream.m3u8"),
    ("Persiana Sonnati", "https://www.parsatv.com/index_files/channels/persianasonnatitv.png", "https://sonhls.persiana.live/hls/stream.m3u8"),
    ("Persiana TV (Persiana Group)", "https://www.parsatv.com/index_files/channels/persianatv.png", "https://euhls.persiana.live/hls/stream.m3u8"),
    ("Persiana Turkiye", "https://www.parsatv.com/index_files/channels/persianaturkey.png", "https://turkhls.persiana.live/hls/stream.m3u8"),
    ("Porchooneh TV", "https://www.parsatv.com/index_files/channels/porchooneh.jpg", "https://oldkors-k0y7s.cfallinone.workers.dev/?url=http://porchooneh.com/hls/live1/stream1.m3u8"),
    ("Project Leon", "https://www.parsatv.com/index_files/channels/projectleon.jpg", "https://pleonhls.wns.live/hls/stream.m3u8"),
    ("Pulse Media", "https://www.parsatv.com/index_files/channels/pulsemedia.jpg", "https://pulsehls.wns.live/hls/stream.m3u8"),
    ("Radio Javan TV", "https://www.parsatv.com/index_files/channels/rjtv.png", "https://rjtvhls.wns.live/hls/stream.m3u8"),
    ("Rahe Nejat TV", "https://www.parsatv.com/index_files/channels/rahenejat.jpg", "https://hls.rahenejat.live/hls/stream.m3u8"),
    ("Ravi TV", "https://www.parsatv.com/index_files/channels/ravitv.png", "https://hls.ravitv.com/hls/stream.m3u8"),
    ("Royal TV", "https://www.parsatv.com/index_files/channels/royaltv.png", "https://arvhls.wns.live/hls/stream.m3u8"),
    ("TM TV", "https://www.parsatv.com/index_files/channels/tmtelevision.png", "https://hls.tmtv.live/hls/stream.m3u8"),
    ("Tasvire Iran", "https://www.parsatv.com/index_files/channels/timtv.png", "https://bozztv.com/1gbw5/tintv/tintv/playlist.m3u8"),
    ("Woman TV", "https://www.parsatv.com/index_files/channels/womantv.jpg", "https://wmtvhls.wns.live/hls/stream.m3u8"),
    ("Telewebion Sport 1", "https://www.parsatv.com/index_files/channels/telewebionvarzeshi1.png", "https://live-aburayhan1105.telewebion.net/ek/sport1/live/1080p/index.m3u8"),
    ("Telewebion Sport 2", "https://www.parsatv.com/index_files/channels/telewebionvarzeshi2.png", "https://live-aburayhan1109.telewebion.net/ek/sport2/live/1080p/index.m3u8"),
    # 2026-09-09: reverted back to .ir per user report -- .net buffers heavily on
    # their real connection even though .ir looked unreachable from here at the
    # time; their on-device result outranks a synthetic curl test from here.
    ("Telewebion Sport 3", "https://www.parsatv.com/index_files/channels/telewebionvarzeshi3.png", "https://live-aburayhan1112.telewebion.ir/ek/sport3/live/1080p/index.m3u8"),
    # user request 2026-09-05: parsatv.com's #persian list re-checked against the full
    # playlist for anything not yet added; these 21 all resolved to a live stream via
    # plain HTML (no headless browser needed this time). Pars-TV and Persiana-Documentary
    # were also found but skipped -- their streams are byte-identical to GEM Mifa Music and
    # Persiana Science respectively, just re-branded pages for the same feed.
    ("Afra Film", "https://www.parsatv.com/index_files/channels/afrafilm.jpg", "https://afrafhls.wns.live/hls/stream.m3u8"),
    ("Arax TV", "https://www.parsatv.com/index_files/channels/araxtv.png", "https://araxhls.wns.live/hls/stream.m3u8"),
    ("Cafe Film", "https://www.parsatv.com/index_files/channels/cafefilm.png", "https://cafefhls.wns.live/hls/stream.m3u8"),
    ("Cafe Trade TV", "https://www.parsatv.com/index_files/channels/cafetrade.png", "https://cafetradehls.wns.live/hls/stream.m3u8"),
    ("Classic TV", "https://www.parsatv.com/index_files/channels/classictv.png", "https://clshls.wns.live/hls/stream.m3u8"),
    ("ICnet", "https://www.parsatv.com/index_files/channels/icnet1.png", "https://icnet1hls.wns.live/hls/stream.m3u8"),
    ("ICnet 2", "https://www.parsatv.com/index_files/channels/icnet2.png", "https://icnet2hls.wns.live/hls/stream.m3u8"),
    ("ICnet 3", "https://www.parsatv.com/index_files/channels/icnet3.png", "https://ic3hls.wns.live/hls/stream.m3u8"),
    ("ITN TV", "https://www.parsatv.com/index_files/channels/itn.png", "https://itnhls.wns.live/hls/stream.m3u8"),
    ("Iran Jewish TV", "https://www.parsatv.com/index_files/channels/iranjewishtv.jpg", "https://corsply-v0s4.cfcross.workers.dev/?url=http://iran620.com:1935/live/IranJewishTv/playlist.m3u8"),
    ("Israel Pars TV", "https://www.parsatv.com/index_files/channels/israelparstv3.jpg", "https://live.pars-israel.com/tmp_hls/iptv/index.m3u8"),
    ("Kanal Jadid", "https://www.parsatv.com/index_files/channels/kanaljadid.png", "https://kjhls.wns.live/hls/stream.m3u8"),
    ("Meta Film", "https://www.parsatv.com/index_files/channels/metafilm.jpg", "https://metafilmhls.wns.live/hls/stream.m3u8"),
    ("Mihan TV", "https://www.parsatv.com/index_files/channels/mihantv.jpg", "https://iptv.mihantv.com/mihantv/playlist.m3u8"),
    ("Mohabat TV", "https://www.parsatv.com/index_files/channels/mohabattv.jpg", "https://5ad386ff92705.streamlock.net/live_transcodermh/ngrp:mohabat.stream_all/playlist.m3u8"),
    ("Oxir TV", "https://www.parsatv.com/index_files/channels/oxirtv.png", "https://hls.oxir.live/hls/stream.m3u8"),
    ("Payvand TV", "https://www.parsatv.com/index_files/channels/payvand.jpg", "https://tgn.bozztv.com/cus01/ucur1/Payvand/playlist.m3u8"),
    ("SL 1", "https://www.parsatv.com/index_files/channels/sl.png", "https://slonehls.wns.live/hls/stream.m3u8"),
    ("SL 2", "https://www.parsatv.com/index_files/channels/sl.png", "https://sltwohls.wns.live/hls/stream.m3u8"),
    ("Shabakeh 7", "https://www.parsatv.com/index_files/channels/shabake7.jpg", "https://sh7hls.wns.live/hls/stream.m3u8"),
    ("YourTime TV", "https://www.parsatv.com/index_files/channels/yourtime.png", "https://live.yourtime.tv/hls/stream.m3u8"),
    # user request 2026-09-13: diffed parsatv.com's #persian list against the full
    # playlist again; these 9 were missing and resolved to a live stream via plain
    # HTML (no headless browser needed). Skipped as genuinely dead/unreachable this
    # round: Simaye Azadi, Sedaye Israel (no stream URL in plain HTML -- likely
    # JS-injected like the GEM family, needs a headless-browser re-check later).
    ("AFN Music", "https://www.parsatv.com/index_files/channels/afnl.png", "https://bozztv.com/1gbw5/tintv2/tintv2/playlist.m3u8"),
    ("Tapesh", "https://www.parsatv.com/index_files/channels/tapesh.png", "https://hls.tapeshtv.live/hls/stream.m3u8"),
    ("4U Family", "https://www.parsatv.com/index_files/channels/4u.png", "https://familyhls.4utv.live/hls/stream.m3u8"),
    ("Didaniha TV", "https://www.parsatv.com/index_files/channels/didanihatv.jpg", "https://932y493eljv8-hls-live.5centscdn.com/did/a5a78758611d40a8beef13f803dd816b.sdp/playlist.m3u8"),
    ("Datis TV", "https://www.parsatv.com/index_files/channels/datis.png", "https://dathls.wns.live/hls/stream.m3u8"),
    ("Romantico TV", "https://www.parsatv.com/index_files/channels/romanticotv.jpg", "https://live.livestreamtv.ca/romanticotvshow/playlist.m3u8"),
    ("Today TV", "https://www.parsatv.com/index_files/channels/todaytv.jpg", "https://live.ontodaytv.com/hls/ontoday.m3u8"),
    ("Hambastegi TV", "https://www.parsatv.com/index_files/channels/hambastegitv.jpg", "https://livestream.5centscdn.com/HambastegiTV/7f3e29c26468b5b1036c2fbe536b5c7b.sdp/playlist.m3u8"),
    ("Cheshmeh Oghab", "https://www.parsatv.com/index_files/channels/cheshmehoghab.png", "https://choghls.wns.live/hls/stream.m3u8"),
]

# GEM TV family, own group per explicit request 2026-09-05 -- own separate
# folder, not lumped into "ایران".
#
# GEM TV family stream URLs, extracted 2026-09-05 by rendering each real
# parsatv.com/name=<slug> page in a headless (real, non-CI) browser and
# reading the actual network request the page's JW/HLS player makes -- a
# plain HTTP client can't see it (it's injected by page JS after load),
# which is exactly why the 2026-07-11 PARSATV_IRAN_EXTRA scrape above wrote
# the whole GEM-* family off as unreachable.
#
# Tried making this fully automatic (re-discover + re-extract on every CI
# run) via Playwright inside this repo's own GitHub Actions workflow --
# confirmed it does NOT work there even after fixing three real bugs along
# the way (handler-attached-after-navigate race, a networkidle wait that
# hangs forever on live-stream pages, an over-broad "gem" substring match).
# Every page loaded fine (no more timeouts) but the player's own stream
# request never fired for ANY channel in CI, while the identical code
# worked interactively from a non-CI machine -- strongly points to
# GitHub Actions' well-known runner IPs getting bot-detected/served a
# stripped page, not a bug in this script. Deliberately left as a static
# list for now rather than chase that further -- per explicit decision
# 2026-09-05, re-extract by hand (see the technique above) when needed
# instead of automating in CI.
#
# 2026-09-13: all persiran.online-proxied entries went dead (404) -- root
# cause was just the proxy's own path moving from /spf-aparat.php to
# /codes/spf-aparat.php (gg.hls2.xyz backend itself never changed), found by
# re-rendering a real parsatv.com page and reading its network request again.
# Re-verified every channel individually via curl after the path fix.
# GEM Series is genuinely dead now (parsatv.com's OWN player shows the same
# 404 on its backend, not just our proxy) -- dropped. GEM Classic, previously
# 404 at 2026-09-05 extraction time, works now -- added. GEM Entertainment
# checked 2026-09-13 -- live, added below. GEM Drama checked same day -- proxy
# returns an HTML page (Cloudflare interstitial), not a stream -- still dead.
#
# Real per-channel logos from GEM Group's own official site (gemgroup.tv/en/channels),
# not the generic parsatv.com placeholder used at first.
GEM_LOGO_BASE = "https://gemgroup.tv/assets/images/channels"
GEM_PROXY_BASE = "https://persiran.online/codes/spf-aparat.php?url="
GEM_TV_CHANNELS = [
    ("GEM TV", f"{GEM_LOGO_BASE}/icon_16.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520TV2%2Fplaylist.m3u8"),
    ("GEM Mifa Music", f"{GEM_LOGO_BASE}/icon_22.png", "https://livestream.5centscdn.com/parstvtvweb1/e8ac8f595b3003ea3d22178c05c67593.sdp/playlist.m3u8"),
    ("GEM Classic", "https://www.parsatv.com/index_files/channels/gemclassic.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520CLASSIC2%2Fplaylist.m3u8"),
    ("GEM Rubix", f"{GEM_LOGO_BASE}/icon_30.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Rubix2%2Fplaylist.m3u8"),
    ("GEM River", f"{GEM_LOGO_BASE}/icon_28.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520Gem%2520River2%2Fplaylist.m3u8"),
    ("GEM Comedy", f"{GEM_LOGO_BASE}/icon_13.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Comedy2%2Fplaylist.m3u8"),
    ("GEM Onyx", f"{GEM_LOGO_BASE}/icon_26.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520Gem%2520Onyx2%2Fplaylist.m3u8"),
    ("GEM Life", f"{GEM_LOGO_BASE}/icon_21.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Life2%2Fplaylist.m3u8"),
    ("GEM Film", f"{GEM_LOGO_BASE}/icon_15.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Film2%2Fplaylist.m3u8"),
    ("GEM Bollywood", f"{GEM_LOGO_BASE}/icon_6.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Bollywood2%2Fplaylist.m3u8"),
    ("GEM Kids", f"{GEM_LOGO_BASE}/icon_19.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Kids2%2Fplaylist.m3u8"),
    ("GEM Junior", f"{GEM_LOGO_BASE}/icon_18.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Junior2%2Fplaylist.m3u8"),
    ("GEM Fit", f"{GEM_LOGO_BASE}/icon_5.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520FIT2%2Fplaylist.m3u8"),
    ("GEM Pixel", f"{GEM_LOGO_BASE}/icon_27.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Pixel2%2Fplaylist.m3u8"),
    ("GEM Food", f"{GEM_LOGO_BASE}/icon_9.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520FOOD2%2Fplaylist.m3u8"),
    ("GEM Entertainment", "https://www.parsatv.com/index_files/channels/gementertainment.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Entertainment_%2Fplaylist.m3u8"),
    ("GEM Documentary", f"{GEM_LOGO_BASE}/icon_14.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FIR%2520-%2520GEM%2520Documentary%2Fplaylist.m3u8"),
    ("GEM Nature", f"{GEM_LOGO_BASE}/icon_25.png", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FGem-Nature%2Fplaylist.m3u8"),
]

# user request 2026-10-02: HD Network 3 / Varzesh (adabmedia.com, found via parsatv.com iframes), T2 TV siblings,
# Persiana Sports -- each in its own group so the daily rebuild keeps them
HD_EXTRA = [
    ("📡 تلوبیون", "شبکه سه (HD)", "https://lb-cdn.sepehrtv.ir/img/channel/logo/tv3-min.png", "https://cp11.adabmedia.com/hls2/tv3test.m3u8"),
    ("📡 تلوبیون", "شبکه سه (HD - پشتیبان)", "https://lb-cdn.sepehrtv.ir/img/channel/logo/tv3-min.png", "https://cp11.adabmedia.com/hls2/tv3.m3u8"),
    ("📡 تلوبیون", "شبکه ورزش (HD)", "https://lb-cdn.sepehrtv.ir/img/channel/VarzeshTV300.png", "https://cp11.adabmedia.com/hls2/varzeshtest.m3u8"),
    # user request 2026-11-13: the adabmedia.com HD feeds are not Telewebion servers, so they keep playing when Telewebion's
    # own feeds drop -- copied into the other two Telewebion folders too.
    ("📡 تلوبیون (مستقیم)", "شبکه ورزش (HD)", "https://lb-cdn.sepehrtv.ir/img/channel/VarzeshTV300.png", "https://cp11.adabmedia.com/hls2/varzeshtest.m3u8"),
    ("📡 تلوبیون (مستقیم)", "شبکه سه (HD)", "https://lb-cdn.sepehrtv.ir/img/channel/logo/tv3-min.png", "https://cp11.adabmedia.com/hls2/tv3test.m3u8"),
    ("📡 تلوبیون (مستقیم)", "شبکه سه (HD - پشتیبان)", "https://lb-cdn.sepehrtv.ir/img/channel/logo/tv3-min.png", "https://cp11.adabmedia.com/hls2/tv3.m3u8"),
    ("📡 تلوبیون ابوریحان", "شبکه ورزش (HD)", "https://lb-cdn.sepehrtv.ir/img/channel/VarzeshTV300.png", "https://cp11.adabmedia.com/hls2/varzeshtest.m3u8"),
    ("📡 تلوبیون ابوریحان", "شبکه سه (HD)", "https://lb-cdn.sepehrtv.ir/img/channel/logo/tv3-min.png", "https://cp11.adabmedia.com/hls2/tv3test.m3u8"),
    ("📡 تلوبیون ابوریحان", "شبکه سه (HD - پشتیبان)", "https://lb-cdn.sepehrtv.ir/img/channel/logo/tv3-min.png", "https://cp11.adabmedia.com/hls2/tv3.m3u8"),
    ("ایران", "T2 Movies", "https://www.parsatv.com/index_files/channels/t2tv.jpg", "https://spf-onetv-9i4j.mycfwrkr.workers.dev/?url=https://ca-rt.onetv.app/T2Movies/index-0.m3u8"),
    ("ایران", "T2 America", "https://www.parsatv.com/index_files/channels/t2tv.jpg", "https://spf-onetv-9i4j.mycfwrkr.workers.dev/?url=https://ca-rt.onetv.app/T2America/index-0.m3u8"),
    ("ایران", "T2 International", "https://www.parsatv.com/index_files/channels/t2tv.jpg", "https://spf-onetv-9i4j.mycfwrkr.workers.dev/?url=https://ca-rt.onetv.app/T2International/index-0.m3u8"),
    ("ایران", "Ekran Movies", "", "https://spf-onetv-9i4j.mycfwrkr.workers.dev/?url=https://ca-rt.onetv.app/EkranMovies/index-0.m3u8"),
    ("⚽ ورزشی", "Persiana Sports 1", "", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FPersiana%2520Sports%2Fplaylist.m3u8"),
    ("⚽ ورزشی", "Persiana Sports 2", "", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FPersiana%2520Sports2%2Fplaylist.m3u8"),
    ("⚽ ورزشی", "Persiana Sports 3", "", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FPersiana%2520Sports3%2Fplaylist.m3u8"),
    ("⚽ ورزشی", "Persiana Sports 4", "", f"{GEM_PROXY_BASE}https%3A%2F%2Fgg.hls2.xyz%2Flive%2FPersiana%2520Sports4%2Fplaylist.m3u8"),
]

# user request 2026-10-29: Telewebion direct (no proxy) "ابوریحان" edge bouquet,
# pulled via ParsiFlix same as the Persiana Lite live-TV playlist added 2026-10-28.
# tvg-id reuses the same IRIB*.ir scheme as the sepehr.m3u-sourced "📡 تلوبیون" group above,
# so these ride the existing telewebion_epg_tree() EPG for free.
ABURAIHAN_EXTRA = [
    ("IRIB1.ir", "شبکه یک", "https://cdn.farsifilix-images.legamart.com/uploads/3009368f-2b92-4450-9eca-6cd7a41353e6.png", "https://live-aburayhan1113.telewebion.ir/ek/tv1/live/1080p/index.m3u8"),
    ("IRIB2.ir", "شبکه دو", "https://cdn.farsifilix-images.legamart.com/uploads/ff1b746e-5737-429d-af10-c6e855b353aa.png", "https://live-aburayhan1113.telewebion.ir/ek/tv2/live/1080p/index.m3u8"),
    ("IRIB3.ir", "شبکه سه", "https://cdn.farsifilix-images.legamart.com/uploads/5a4a1f6a-8fb6-434d-a284-4890491047ab.png", "https://live-aburayhan1105.telewebion.ir/ek/tv3/live/1080p/index.m3u8"),
    ("IRIB4.ir", "شبکه چهار", "https://cdn.farsifilix-images.legamart.com/uploads/2f0fb872-6da4-4090-a81b-23f4234026e4.png", "https://live-aburayhan1104.telewebion.ir/ek/tv4/live/576p/index.m3u8"),
    ("IRIBTehran.ir", "شبکه تهران", "https://cdn.farsifilix-images.legamart.com/uploads/dec3a52a-1940-409e-a63a-43595ca126b6.png", "https://live-aburayhan1104.telewebion.ir/ek/tehran/live/576p/index.m3u8"),
    ("IRINN.ir", "شبکه خبر", "https://cdn.farsifilix-images.legamart.com/uploads/c47c3e39-15cb-41f1-b5da-610a45251fed.png", "https://live-aburayhan1105.telewebion.ir/ek/irinn/live/1080p/index.m3u8"),
    ("Nasim.ir", "شبکه نسیم", "https://cdn.farsifilix-images.legamart.com/uploads/56eafff6-38d6-4931-8504-e1c46440fb6b.png", "https://live-aburayhan1109.telewebion.ir/ek/nasim/live/1080p/index.m3u8"),
    ("ifilm.ir", "شبکه ifilm", "https://cdn.farsifilix-images.legamart.com/uploads/8c63d2cb-4a7e-41b5-985f-d6490c3c4dc8.png", "https://live-aburayhan1113.telewebion.ir/ek/ifilm/live/1080p/index.m3u8"),
    ("VarzeshTV.ir", "شبکه ورزش", "https://cdn.farsifilix-images.legamart.com/uploads/73c5a1f2-3bb6-459e-a889-a961a384abcc.png", "https://live-aburayhan1107.telewebion.ir/ek/varzesh/live/1080p/index.m3u8"),
    ("Faratar.ir", "فراتر", "https://cdn.farsifilix-images.legamart.com/channels/73ad1be0-306b-4f95-9bbc-d86abdf747d8.png", "https://live-aburayhan1109.telewebion.ir/ek/faratar/live/1080p/index.m3u8"),
    ("Hdtest.ir", "تماشا", "", "https://live-aburayhan1113.telewebion.ir/ek/hdtest/live/1080p/index.m3u8"),
    ("Pooya.ir", "پویا", "", "https://live-aburayhan1113.telewebion.ir/ek/pooya/live/1080p/index.m3u8"),
    ("Namayesh.ir", "نمایش", "", "https://live-aburayhan1113.telewebion.ir/ek/namayesh/live/1080p/index.m3u8"),
    ("Mostanad.ir", "مستند", "", "https://live-aburayhan1113.telewebion.ir/ek/mostanad/live/1080p/index.m3u8"),
    ("Quran.ir", "قرآن", "", "https://live-aburayhan1113.telewebion.ir/ek/quran/live/1080p/index.m3u8"),
    ("Amouzesh.ir", "آموزش", "", "https://live-aburayhan1113.telewebion.ir/ek/amouzesh/live/576p/index.m3u8"),
    ("Salamat.ir", "سلامت", "", "https://live-aburayhan1113.telewebion.ir/ek/salamat/live/576p/index.m3u8"),
    ("Ofogh.ir", "افق", "", "https://live-aburayhan1113.telewebion.ir/ek/ofogh/live/1080p/index.m3u8"),
    ("Omid.ir", "امید", "", "https://live-aburayhan1113.telewebion.ir/ek/omid/live/1080p/index.m3u8"),
    ("Irinn2.ir", "خبر 2", "", "https://live-aburayhan1113.telewebion.ir/ek/irinn2/live/1080p/index.m3u8"),
    ("Azarbayjangharbi.ir", "آذربایجان غربی", "", "https://live-aburayhan1113.telewebion.ir/ek/azarbayjangharbi/live/576p/index.m3u8"),
    ("Sahand.ir", "سهند", "", "https://live-aburayhan1113.telewebion.ir/ek/sahand/live/1080p/index.m3u8"),
    ("Alborz.ir", "البرز", "", "https://live-aburayhan1113.telewebion.ir/ek/alborz/live/1080p/index.m3u8"),
    ("Esfahan.ir", "اصفهان", "", "https://live-aburayhan1113.telewebion.ir/ek/esfahan/live/576p/index.m3u8"),
    ("Sabalan.ir", "سبلان", "", "https://live-aburayhan1113.telewebion.ir/ek/sabalan/live/576p/index.m3u8"),
    ("Ilam.ir", "ایلام", "", "https://live-aburayhan1113.telewebion.ir/ek/ilam/live/576p/index.m3u8"),
    ("Bushehr.ir", "بوشهر", "", "https://live-aburayhan1113.telewebion.ir/ek/bushehr/live/576p/index.m3u8"),
    ("Jahanbin.ir", "جهانبین", "", "https://live-aburayhan1113.telewebion.ir/ek/jahanbin/live/576p/index.m3u8"),
    ("Abadan.ir", "آبادان", "", "https://live-aburayhan1113.telewebion.ir/ek/abadan/live/1080p/index.m3u8"),
    ("Khorasanrazavi.ir", "خراسان رضوی", "", "https://live-aburayhan1113.telewebion.ir/ek/khorasanrazavi/live/1080p/index.m3u8"),
    ("Atrak.ir", "اترک", "", "https://live-aburayhan1113.telewebion.ir/ek/atrak/live/576p/index.m3u8"),
    ("Khalijefars.ir", "خلیج فارس", "", "https://live-aburayhan1113.telewebion.ir/ek/khalijefars/live/576p/index.m3u8"),
    ("Khoozestan.ir", "خوزستان", "", "https://live-aburayhan1113.telewebion.ir/ek/khoozestan/live/576p/index.m3u8"),
    ("Eshragh.ir", "اشراق", "", "https://live-aburayhan1113.telewebion.ir/ek/eshragh/live/1080p/index.m3u8"),
    ("Semnan.ir", "سمنان", "", "https://live-aburayhan1113.telewebion.ir/ek/semnan/live/576p/index.m3u8"),
    ("Hamoon.ir", "هامون", "", "https://live-aburayhan1113.telewebion.ir/ek/hamoon/live/1080p/index.m3u8"),
    ("Fars.ir", "فارس", "", "https://live-aburayhan1113.telewebion.ir/ek/fars/live/1080p/index.m3u8"),
    ("Qazvin.ir", "قزوین", "", "https://live-aburayhan1113.telewebion.ir/ek/qazvin/live/1080p/index.m3u8"),
    ("Noor.ir", "نور", "", "https://live-aburayhan1113.telewebion.ir/ek/noor/live/1080p/index.m3u8"),
    ("Aflak.ir", "لرستان", "", "https://live-aburayhan1113.telewebion.ir/ek/aflak/live/576p/index.m3u8"),
    ("Kerman.ir", "کرمان", "", "https://live-aburayhan1113.telewebion.ir/ek/kerman/live/1080p/index.m3u8"),
    ("Zagros.ir", "زاگرس", "", "https://live-aburayhan1113.telewebion.ir/ek/zagros/live/576p/index.m3u8"),
    ("Dena.ir", "دنا", "", "https://live-aburayhan1113.telewebion.ir/ek/dena/live/576p/index.m3u8"),
    ("Kish.ir", "کیش", "", "https://live-aburayhan1113.telewebion.ir/ek/kish/live/576p/index.m3u8"),
    ("Sabz.ir", "گلستان", "", "https://live-aburayhan1113.telewebion.ir/ek/sabz/live/576p/index.m3u8"),
    ("Baran.ir", "باران", "", "https://live-aburayhan1113.telewebion.ir/ek/baran/live/1080p/index.m3u8"),
    ("Kordestan.ir", "کردستان", "", "https://live-aburayhan1113.telewebion.ir/ek/kordestan/live/1080p/index.m3u8"),
    ("Taban.ir", "یزد", "", "https://live-aburayhan1113.telewebion.ir/ek/taban/live/576p/index.m3u8"),
    ("Tabarestan.ir", "تبرستان", "", "https://live-aburayhan1113.telewebion.ir/ek/tabarestan/live/576p/index.m3u8"),
    ("Aftab.ir", "آفتاب", "", "https://live-aburayhan1113.telewebion.ir/ek/aftab/live/576p/index.m3u8"),
    ("Mahabad.ir", "مهاباد", "", "https://live-aburayhan1113.telewebion.ir/ek/mahabad/live/1080p/index.m3u8"),
    ("Sina.ir", "همدان", "", "https://live-aburayhan1113.telewebion.ir/ek/sina/live/1080p/index.m3u8"),
    ("Khavaran.ir", "خاوران", "", "https://live-aburayhan1113.telewebion.ir/ek/khavaran/live/1080p/index.m3u8"),
    ("Tv1plus.ir", "مثبت یک", "", "https://live-aburayhan1113.telewebion.ir/ek/tv1plus/live/1080p/index.m3u8"),
    ("Labbayk.ir", "لبیک", "", "https://live-aburayhan1113.telewebion.ir/ek/labbayk/live/720p/index.m3u8"),
    ("Razavi.ir", "رضوی", "", "https://live-aburayhan1113.telewebion.ir/ek/razavi/live/720p/index.m3u8"),
    ("Velayat.ir", "ولایت", "", "https://live-aburayhan1113.telewebion.ir/ek/velayat/live/720p/index.m3u8"),
    ("Karoon.ir", "کارون", "", "https://live-aburayhan1113.telewebion.ir/ek/karoon/live/576p/index.m3u8"),
    ("Sport1.ir", "تلوبیون اسپرت 1", "", "https://live-aburayhan1113.telewebion.ir/ek/sport1/live/1080p/index.m3u8"),
    ("Sport2.ir", "تلوبیون اسپرت 2", "", "https://live-aburayhan1113.telewebion.ir/ek/sport2/live/1080p/index.m3u8"),
    ("Sport3.ir", "تلوبیون اسپرت 3", "", "https://live-aburayhan1113.telewebion.ir/ek/sport3/live/1080p/index.m3u8"),
    ("Basij.ir", "بسیج", "", "https://live-aburayhan1113.telewebion.ir/ek/basij/live/720p/index.m3u8"),
    ("Nesfejahan.ir", "نصف جهان", "", "https://live-aburayhan1113.telewebion.ir/ek/nesfejahan/live/720p/index.m3u8"),
    ("Kawthar.ir", "الکوثر", "", "https://live-aburayhan1113.telewebion.ir/ek/kawthar/live/576p/index.m3u8"),
    ("Presstv.ir", "پرس تی‌وی", "", "https://live-aburayhan1113.telewebion.ir/ek/presstv/live/576p/index.m3u8"),
    ("Negarestan.ir", "نگارستان", "", "https://live-aburayhan1113.telewebion.ir/ek/negarestan/live/1080p/index.m3u8"),
    ("Caspian.ir", "کاسپین", "", "https://live-aburayhan1113.telewebion.ir/ek/caspian/live/1080p/index.m3u8"),
]

# user request 2026-07-11: pulled out of "ایران" (iptv-org) group -- its alive-check flags
# these dead intermittently under load -- and moved to end of پرشیانا instead
_PERSIANA_EXTRA = [
    ("FX1.ir",       "FX TV 1",    "https://fxtvhls.wns.live/hls/stream.m3u8"),
    ("FX2.ir",       "FX TV 2",    "https://toonixhls.wns.live/hls/stream.m3u8"),
    ("MTC.us",       "MTC TV",     "https://mtchls.wns.live/hls/stream.m3u8"),
    ("AVAFamily.ir", "AVA Family", "https://familyhls.avatv.live/hls/stream.m3u8"),
]
_PERSIANA_EXTRA_IDS = [tid for tid, _, _ in _PERSIANA_EXTRA]

# ponytail: Aparat's own HLS manifest tokens expire in ~5h, so entries point at a
# Worker (aparat-vod-proxy) that re-resolves a fresh link per play, same as Sepehr VOD.
APARAT_PROXY_BASE = "https://aparat-vod-proxy.samhouston010.workers.dev"
# curated "full movie" playlists (found via search, spanning genres) -- Aparat has no
# movie-category API like Sepehr's, so this is the closest equivalent. Max quality on
# Aparat tops out at 720p platform-wide (verified against ~60 videos incl. ones titled
# "1080p HD") -- there is no true 1080p to filter for.
APARAT_MOVIE_PLAYLISTS = [
    276140, 22120472, 492423, 6193963, 596480, 491715, 349482, 4446258, 259766, 243450,
    1030868, 348420, 23420922, 10115234, 1874423, 12062357, 6625238, 9753476, 853106,
    493601, 354624, 11895670, 851074, 491733, 655135, 388745,
]


def _aparat_alive(uid):
    """Pirated-movie reuploads get taken down often -- the playlist API's cached
    listing lags behind removals (~35% of a batch were already 404 on Aparat's own
    show endpoint), so confirm each one still resolves before publishing it."""
    try:
        d = json.loads(fetch(f"https://www.aparat.com/api/fa/v1/video/video/show/videohash/{uid}"))
    except Exception:
        return False
    return not isinstance(d.get("data"), list)


def fetch_aparat_vod(workers=15):
    """Returns (entries, epg_tv_element). Aparat's playlist API already gives a
    synopsis per video, so a synthetic EPG entry (same trick as Sepehr VOD -- a
    fake 24h-wide 'now playing' window, since VOD has no real airtime) lets
    TiviMate's Info panel show it."""
    seen = set()
    candidates = []
    for pid in APARAT_MOVIE_PLAYLISTS:
        try:
            data = json.loads(fetch(f"https://www.aparat.com/api/fa/v1/video/playlist/one/playlist_id/{pid}"))
        except Exception as e:
            print(f"Aparat playlist {pid} failed: {e}", flush=True)
            continue
        for item in data.get("included") or []:
            if item.get("type") != "Video":
                continue
            a = item["attributes"]
            vid, uid = a.get("id"), a.get("uid")
            if not uid or vid in seen or a.get("process") != "done":
                continue
            try:
                if int(a.get("duration") or 0) < 1200:  # skip trailers/clips, keep full movies (20min+)
                    continue
            except ValueError:
                continue
            title = html.unescape(a.get("title") or "").strip()
            if not title:
                continue
            seen.add(vid)
            poster = a.get("big_poster") or a.get("medium_poster") or ""
            desc = html.unescape(a.get("description") or "").strip()
            tvg_id = f"aparat{vid}"
            extinf = f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-logo="{poster}" group-title="\U0001f3ac آپارات VOD - فیلم سینمایی",{title}'
            candidates.append((uid, tvg_id, extinf, title, desc, poster))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        alive = dict(zip((u for u, *_ in candidates), pool.map(_aparat_alive, (u for u, *_ in candidates))))
    dead = sum(1 for u, *_ in candidates if not alive[u])
    if dead:
        print(f"Aparat VOD: dropped {dead} dead/removed videos", flush=True)
    live = [c for c in candidates if alive[c[0]]]
    entries = [(extinf, f"{APARAT_PROXY_BASE}/play/{uid}") for uid, tvg_id, extinf, title, desc, poster in live]

    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    epg_start = (now - timedelta(hours=12)).strftime("%Y%m%d%H%M%S +0000")
    epg_stop = (now + timedelta(hours=12)).strftime("%Y%m%d%H%M%S +0000")
    tv = ET.Element("tv")
    for uid, tvg_id, extinf, title, desc, poster in live:
        ch = ET.SubElement(tv, "channel", {"id": tvg_id})
        ET.SubElement(ch, "display-name").text = title
        if poster:
            ET.SubElement(ch, "icon", {"src": poster})
        pe = ET.SubElement(tv, "programme", {"start": epg_start, "stop": epg_stop, "channel": tvg_id})
        ET.SubElement(pe, "title", {"lang": "fa"}).text = title
        if desc:
            ET.SubElement(pe, "desc", {"lang": "fa"}).text = desc
        if poster:
            ET.SubElement(pe, "icon", {"src": poster})
    return entries, tv


def fetch_fox26_vod(max_items=300):
    entries = []
    for page in range(1, 50):
        if len(entries) >= max_items:
            break
        url = FOX26_SITEMAP_BASE + (f"&page={page}" if page > 1 else "")
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as r:
                xml = r.read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"Fox26 sitemap page {page} failed: {e}", flush=True)
            break
        titles  = re.findall(r"<video:title>(.*?)</video:title>", xml)
        thumbs  = re.findall(r"<video:thumbnail_loc>(.*?)</video:thumbnail_loc>", xml)
        content = re.findall(r"<video:content_loc>(.*?)</video:content_loc>", xml)
        if not titles:
            break
        for title, thumb, stream_url in zip(titles, thumbs, content):
            if len(entries) >= max_items:
                break
            thumb = thumb or FOX26_LOGO
            extinf = f'#EXTINF:-1 group-title="\U0001f4fa Fox 26 Houston VOD" tvg-logo="{thumb}",{title}'
            entries.append((extinf, stream_url))
        if len(titles) < 10:   # last partial page
            break
    return entries


def _namakade_movie(path, workers_ignore=None):
    try:
        req = urllib.request.Request("https://namakade.com" + path, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as r:
            html_text = r.read().decode("utf-8", errors="ignore")
    except Exception:
        return None
    m = re.search(r"media\.negahestan\.com/ipnx/media/movies/[A-Za-z0-9_\-]+\.mp4", html_text)
    if not m:
        return None
    title_m = re.search(r"<title>([^<]*)</title>", html_text)
    thumb_m = re.search(r'og:image" content="([^"]+)"', html_text)
    title = (title_m.group(1).split("|")[0].strip() if title_m else path.rsplit("/", 1)[-1])
    thumb = thumb_m.group(1) if thumb_m else ""
    return title, thumb, "https://" + m.group(0)


def fetch_namakade_vod(workers=15):
    """IranProud's movie catalog, mirrored at namakade.com (branded 'Negahestan' in
    page titles/media CDN). No sitemap -- the /movies page itself lists ~130 unique
    titles across its category carousels, so that single page is the crawl seed.
    Each movie's mp4 is a plain unprotected file (verified: no referer/token check,
    plays via bare curl), so entries link straight to media.negahestan.com -- no
    proxy needed, unlike Aparat/Sepehr VOD."""
    try:
        req = urllib.request.Request(NAMAKADE_MOVIES_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as r:
            listing = r.read().decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"Namakade movies listing failed: {e}", flush=True)
        return []
    paths = sorted(set(re.findall(r'href="(/(?:iran-1-movies|movies)/[^"]+)"', listing)))
    entries = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(_namakade_movie, paths):
            if not result:
                continue
            title, thumb, stream = result
            extinf = f'#EXTINF:-1 group-title="\U0001f3ac IranProud VOD" tvg-logo="{thumb}",{title}'
            entries.append((extinf, stream))
    return entries


def _arte_program(pid, _retries=4):
    err = None
    for attempt in range(_retries + 1):
        try:
            data = json.loads(fetch(f"{ARTE_API}/{pid}"))
            err = None
            break
        except urllib.error.HTTPError as e:
            err = e
            if attempt < _retries:
                # ponytail: shared CI IPs hit ARTE's rate limit much harder than a
                # home IP does (confirmed via GitHub Actions logs: 429 on ~93% of
                # requests) -- honor Retry-After when given, otherwise back off hard.
                wait = e.headers.get("Retry-After") if e.code == 429 else None
                time.sleep(float(wait) if wait else 2 ** (attempt + 1))
        except Exception as e:
            err = e
            if attempt < _retries:
                time.sleep(0.5 * (attempt + 1))
    if err is not None:
        return ("error", repr(err))
    attrs = (data.get("data") or {}).get("attributes") or {}
    meta = attrs.get("metadata") or {}
    if (meta.get("duration") or {}).get("seconds", 0) < 3000:  # ~50min -- drop clips/magazine segments
        return ("short", None)
    hls = next((s["url"] for s in (attrs.get("streams") or [])
                if s.get("protocol") == "API_HLS_NG_MA" and s.get("url")), None)
    if not hls:
        return ("nohls", None)
    title = meta.get("title") or pid
    if meta.get("subtitle"):
        title = f"{title} - {meta['subtitle']}"
    desc = (meta.get("description") or "").strip()
    images = meta.get("images") or []
    poster = images[0]["url"] if images else ""
    # ponytail: TiviMate buckets entries into its Movies tab (poster grid) by the
    # stream URL's file extension, not group-title -- .m3u8 stays in the plain
    # channel list. ARTE's HLS is CMAF (fragmented-mp4 segments addressed by byte
    # range inside one file per quality), so the plain progressive file is just the
    # sub-manifest URL with .m3u8 swapped for .mp4 -- no extra API call needed, and
    # it's a different host to api.arte.tv so it doesn't feed the same 429s. User
    # wants both: the existing HLS entry stays, and this mp4 gets a second entry
    # so the same title also shows up in the Movies poster grid.
    mp4 = None
    try:
        master = fetch(hls).decode("utf-8", errors="ignore")
        mp4 = _arte_best_mp4(master)
    except Exception:
        pass
    return ("ok", (pid, title, desc, poster, hls, mp4))


def _arte_best_mp4(master_text):
    lines = master_text.splitlines()
    best = None
    for i, line in enumerate(lines):
        if not (line.startswith("#EXT-X-STREAM-INF") and "avc1" in line):
            continue
        m = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
        if not m or i + 1 >= len(lines):
            continue
        sub_url = lines[i + 1].strip()
        if not sub_url.endswith(".m3u8"):
            continue
        pixels = int(m.group(1)) * int(m.group(2))
        if best is None or pixels > best[0]:
            best = (pixels, sub_url[:-len(".m3u8")] + ".mp4")
    return best[1] if best else None


ARTE_CACHE_FILE = "arte_vod_cache.json"


def fetch_arte_vod(workers=4):
    """ARTE (Franco-German public broadcaster) VOD. Unlike Sepehr/Aparat, streams are
    plain HLS with no session token (verified: static long-lived Cache-Control, no
    expiring query params) -- entries link straight to the CDN, no proxy needed.
    The sitemap carries no category tag, so duration >=50min is the stand-in filter
    for "real film" vs magazine/news clips (same idea as Aparat's duration cutoff).

    ponytail: GitHub's shared CI IPs get rate-limited (429) far harder than a home IP
    -- a full 3666-item run there mostly failed even with retries/backoff, and a fix
    that just waits it out would take an hour+ every single day on a private repo's
    Actions minutes budget. So the per-program lookup result is cached in
    ARTE_CACHE_FILE (committed to the repo) keyed by program id; each run only fetches
    ids newly added to the sitemap (normally a handful/day) and prunes ids the sitemap
    dropped. The expensive first pass runs once from a non-rate-limited machine."""
    try:
        xml_ = fetch(ARTE_SITEMAP).decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"ARTE sitemap failed: {e}", flush=True)
        xml_ = ""
    pids = sorted(set(re.findall(r"/en/videos/([A-Za-z0-9-]+)/", xml_)))
    print(f"ARTE sitemap: {len(pids)} programs", flush=True)

    try:
        with open(ARTE_CACHE_FILE, encoding="utf-8") as f:
            cache = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        cache = {}

    pid_set = set(pids)
    cache = {pid: v for pid, v in cache.items() if pid in pid_set}  # drop ids no longer in the sitemap
    new_pids = [p for p in pids if p not in cache]
    print(f"ARTE cache: {len(cache)} known, {len(new_pids)} new", flush=True)

    if new_pids:
        counts = {}
        sample_errors = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for pid, (kind, payload) in zip(new_pids, pool.map(_arte_program, new_pids)):
                counts[kind] = counts.get(kind, 0) + 1
                if kind == "ok":
                    _, title, desc, poster, hls, mp4 = payload
                    cache[pid] = {"kind": "ok", "title": title, "desc": desc, "poster": poster,
                                  "hls": hls, "mp4": mp4}
                else:
                    cache[pid] = {"kind": kind}
                    if kind == "error" and len(sample_errors) < 5:
                        sample_errors.append(payload)
        print(f"ARTE fetch breakdown: {counts}", flush=True)
        if sample_errors:
            print(f"ARTE sample errors: {sample_errors}", flush=True)
        with open(ARTE_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)

    results = [(pid, v["title"], v["desc"], v["poster"], v["hls"], v.get("mp4"))
               for pid, v in cache.items() if v.get("kind") == "ok"]

    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    epg_start = (now - timedelta(hours=12)).strftime("%Y%m%d%H%M%S +0000")
    epg_stop = (now + timedelta(hours=12)).strftime("%Y%m%d%H%M%S +0000")
    tv = ET.Element("tv")
    entries = []

    def _add(tvg_id, title, desc, poster, stream):
        extinf = f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-logo="{poster}" group-title="\U0001f3ac ARTE VOD",{title}'
        entries.append((extinf, stream))
        ch = ET.SubElement(tv, "channel", {"id": tvg_id})
        ET.SubElement(ch, "display-name").text = title
        if poster:
            ET.SubElement(ch, "icon", {"src": poster})
        pe = ET.SubElement(tv, "programme", {"start": epg_start, "stop": epg_stop, "channel": tvg_id})
        ET.SubElement(pe, "title", {"lang": "en"}).text = title
        if desc:
            ET.SubElement(pe, "desc", {"lang": "en"}).text = desc
        if poster:
            ET.SubElement(pe, "icon", {"src": poster})

    for pid, title, desc, poster, hls, mp4 in results:
        _add(f"arte{pid}", title, desc, poster, hls)
        # ponytail: reverted 2026-07-11 -- the .mp4 Movies-tab copy was video-only
        # (ARTE's CMAF delivery keeps audio as a separate HLS track group entirely;
        # there's no single muxed file to grab), so it played silently. No fix
        # without a server-side proxy to remux video+audio, out of scope for now.
    return entries, tv


def fetch_iranintl_vod():
    req = urllib.request.Request(IRAN_INTL_SITEMAP, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        xml = r.read().decode("utf-8", errors="ignore")
    # ponytail: regex is fine here, sitemap is structured, no need for XML parser
    titles = re.findall(r"<video:title>(.*?)</video:title>", xml)
    thumbs = re.findall(r"<video:thumbnail_loc>(.*?)</video:thumbnail_loc>", xml)
    videos = re.findall(r"<video:content_loc>(.*?)</video:content_loc>", xml)
    dates  = re.findall(r"<video:publication_date>(.*?)</video:publication_date>", xml)
    # ponytail: user only wants today's daily VOD, not the sitemap's full ~9-day backlog
    today = max(d[:10] for d in dates) if dates else ""
    entries = []
    for title, thumb, url, date in zip(titles, thumbs, videos, dates):
        if date[:10] != today:
            continue
        # Convert MP4 URL to HLS: .../1/{vid}/{uuid}_240p.mp4 → .../1/{vid}/hls/{uuid}.m3u8
        hls = re.sub(r'/([0-9a-f-]+)_\d+p\.mp4$', r'/hls/\1.m3u8', url)
        extinf = f'#EXTINF:-1 group-title="\U0001f4f9 ایران اینترنشنال VOD" tvg-logo="{thumb}",{title}'
        entries.append((extinf, hls))
    return entries



HEADERS = {"User-Agent": "Mozilla/5.0"}

_AF_NORMAL = "\n".join([
    "#EXTVLCOPT:network-caching=2000",
    "#EXTVLCOPT:http-reconnect=true",
    "#EXTVLCOPT:http-continuous=true",
    "#KODIPROP:inputstream=inputstream.adaptive",
    "#KODIPROP:inputstream.adaptive.manifest_type=hls",
    "#KODIPROP:inputstream.adaptive.stream_selection_type=adaptive",
])
_AF_TELE = "\n".join([
    "#EXTVLCOPT:network-caching=8000",
    "#EXTVLCOPT:http-reconnect=true",
    "#EXTVLCOPT:http-continuous=true",
    "#KODIPROP:inputstream=inputstream.adaptive",
    "#KODIPROP:inputstream.adaptive.manifest_type=hls",
    "#KODIPROP:inputstream.adaptive.stream_selection_type=adaptive",
])
_AF_EC = "\n".join([
    "#EXTVLCOPT:network-caching=15000",
    "#EXTVLCOPT:http-reconnect=true",
    "#EXTVLCOPT:http-continuous=true",
    "#KODIPROP:inputstream=inputstream.adaptive",
    "#KODIPROP:inputstream.adaptive.manifest_type=hls",
    "#KODIPROP:inputstream.adaptive.stream_selection_type=adaptive",
])

SOURCES = [
    ("📺 پرشیانا", "https://raw.githubusercontent.com/Samhouston010/persiana-tv-epg/main/persiana.m3u"),
    ("📡 تلوبیون",  "https://raw.githubusercontent.com/Samhouston010/sepehr-irib-epg/main/sepehr.m3u"),
    # group=None: each entry already carries its own per-category group-title (🎬 سپهر <دسته>)
    # ponytail: Sepehr VOD suspended by user request 2026-08-22 — playlist got too heavy,
    # can re-enable later if wanted.
    # (None, "https://raw.githubusercontent.com/Samhouston010/sepehr-irib-epg/main/sepehr_vod.m3u"),
    # ponytail: Sepehr disabled by user request 2026-07-01 — token bound to Cloudflare IP,
    # 403s outside Iran, so it never played in TiviMate anyway.
    # ("📡 سپهر",    "https://raw.githubusercontent.com/Samhouston010/sepehr-irib-epg/main/sepehr_live.m3u"),
    # apsattv.com re-publishes Whale TV+'s full lineup (~360ch) and refreshes it themselves
    # every few weeks -- fetched fresh on every daily build, so it self-updates with no extra script.
    # ponytail: Whale TV + "و غیره" apsattv dumps disabled by user request 2026-07-11 -- playlist
    # got too crowded (~4500 combined entries incl. Korea Movies/Discovery etc via xumo/vizio).
    # ("🐋 وال تی وی", "https://www.apsattv.com/whaletvplus_all.m3u"),
    # apsattv.com FAST-channel dumps -- same self-update pattern (all fetched fresh on every daily build).
    # Several tuples sharing one group name just accumulate under it, no code change needed.
    # User's own notes: Orka/Metax/Galxy.TV have some geo-blocked or dead entries; Kogantvplus mostly needs an AU IP.
    # ("➕ و غیره", "https://www.apsattv.com/rakutentv-uk.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/rakutentv-fr.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/distro.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/vizio.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/vidaa.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/orka.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/kogantvplus.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/metax.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/freelivesports.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/galxytv.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/localnow.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/tclplus.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/hp.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/igocast.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/rewardedtv.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/xumo.m3u"),
    # ("➕ و غیره", "https://www.apsattv.com/cineverse.m3u"),
    # ponytail: disabled by user request 2026-07-11 -- these are FAST channels (Tubi/Plex/
    # Pluto/Roku/Samsung's live-loop lineups), not real per-title VOD. User wanted VOD like
    # Aparat/Sepehr, list got too crowded with 2221 channel entries for something they didn't
    # want. Left here in case a real per-title VOD source for one of these turns up later.
    # ("🎬 فیلم رایگان جهانی", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/tubi_all.m3u"),
    # ("🎬 فیلم رایگان جهانی", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/plex_us.m3u"),
    # ("🎬 فیلم رایگان جهانی", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/plutotv_us.m3u"),
    # ("🎬 فیلم رایگان جهانی", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/roku_all.m3u"),
    # ("🎬 فیلم رایگان جهانی", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/samsungtvplus_us.m3u"),
]

EPG_SOURCES = [
    "https://raw.githubusercontent.com/Samhouston010/persiana-tv-epg/main/persiana.xml.gz",
    "https://raw.githubusercontent.com/Samhouston010/sepehr-irib-epg/main/sepehr.xml.gz",
    "https://raw.githubusercontent.com/Samhouston010/sepehr-irib-epg/main/sepehr_vod.xml.gz",  # re-enabled 2026-09-05
]
# (Telewebion's real programme titles are built straight from its public API by telewebion_epg_tree() below.)

GROUP_RE = re.compile(r'group-title="[^"]*"')

def _ch(name, logo, stream):
    return ('#EXTINF:-1 group-title="\U0001f4f0 خبر" tvg-logo="%s",%s' % (logo, name), stream)

def _hch(name, logo, stream):
    return ('#EXTINF:-1 group-title="\U0001f3d9 هیوستن" tvg-logo="%s",%s' % (logo, name), stream)

def _mch(name, logo, stream):
    return ('#EXTINF:-1 group-title="\U0001f3b5 موزیک عربی" tvg-logo="%s",%s' % (logo, name), stream)

def _musch(name, logo, stream):
    return ('#EXTINF:-1 group-title="\U0001f3b5 موسیقی" tvg-logo="%s",%s' % (logo, name), stream)

def _moch(name, logo, stream):
    return ('#EXTINF:-1 group-title="\U0001f3ac مووی" tvg-logo="%s",%s' % (logo, name), stream)

# user request 2026-07-14: these 24 were scraped from parsatv.com and added straight to
# playlist.m3u on 2026-07-13 (commit 42014e26), never into this script -- so every rebuild
# since (daily cron + this one) silently wiped them out again. Moved into build.py so they
# survive. Popstar! TV and CineLife dropped here already -- DNS no longer resolves for either.
PARSATV_MOVIE_EXTRA = [
    _moch("Biz Cinema",     "https://www.parsatv.com/index_files/channels/bizcinema.jpg", "https://fl.biztv.media/cinema_720_EMfSyXgoRdiIHgldXTZICucKTIeCKO/playlist.m3u8"),
    _moch("Biz TV",         "https://www.parsatv.com/index_files/channels/biztv.jpg", "https://fl.biztv.media/biz_tv_720_uni8jhub4h8fub4idejswh8dh3j94finbu4nidj39inwsj92in3d/playlist.m3u8"),
    _moch("NTV Afrique",    "https://www.parsatv.com/index_files/channels/ntvafrique.png", "https://strhlslb01.streamakaci.tv/str_ntv_ntv/str_ntv_ntv_multi/playlist.m3u8"),
    _moch("Carac 1",        "https://www.parsatv.com/index_files/channels/carac.jpg", "https://edge17.vedge.infomaniak.com/livecast/ik:event/playlist.m3u8"),
    _moch("Carac 2",        "https://www.parsatv.com/index_files/channels/carac.jpg", "https://edge18.vedge.infomaniak.com/livecast/ik:onefmmd/playlist.m3u8"),
    _moch("Carac 3",        "https://www.parsatv.com/index_files/channels/carac.jpg", "https://edge14.vedge.infomaniak.com/livecast/ik:lfmmd/playlist.m3u8"),
    _moch("Carac 4",        "https://www.parsatv.com/index_files/channels/carac.jpg", "https://edge17.vedge.infomaniak.com/livecast/ik:compack_media_1/playlist.m3u8"),
    _moch("TV100 Greece",   "https://www.parsatv.com/index_files/channels/tv100greece.jpg", "https://gwebstream.net/hls/master.m3u8"),
    _moch("Groovy TV",      "https://www.parsatv.com/index_files/channels/groovytv.jpg", "https://web.onair-radio.eu/groovytv/groovytv/playlist.m3u8"),
    _moch("Dove Channel",   "https://www.parsatv.com/index_files/channels/dovechannel.png", "https://linear-896.frequency.stream/dist/xumo/896/hls/master/playlist.m3u8"),
    _moch("AfroLand TV",    "https://www.parsatv.com/index_files/channels/afrolandtv.jpg", "https://alt-al.otteravision.com/alt/al/al.m3u8"),
    _moch("Revry TV",       "https://www.parsatv.com/index_files/channels/revrytv.jpg", "https://03e7e5beea1d42fea576037d67f531eb.mediatailor.us-east-1.amazonaws.com/v1/master/44f73ba4d03e9607dcd9bebdcb8494d86964f1d8/RakutenTV-eu_Revry/playlist.m3u8"),
    _moch("Nolly Africa",   "https://www.parsatv.com/index_files/channels/nollyafrica.jpg", "https://amg02784-nollyafricafast-amg02784c1-cineverse-us-1124.playouts.now.amagi.tv/playlist/amg02784-nollyafricafast-nollyafricahd-cineverseus/playlist.m3u8"),
    _moch("MyTime Movie",   "https://www.parsatv.com/index_files/channels/mytimemovie.jpg", "https://appletree-mytime-samsungbrazil.amagi.tv/playlist.m3u8"),
    _moch("MovieSphere",    "https://www.parsatv.com/index_files/channels/moviesphere.jpg", "https://moviesphereuk-samsunguk.amagi.tv/playlist.m3u8"),
    _moch("Cowboy Movie",   "https://www.parsatv.com/index_files/channels/cowboymovie.jpg", "https://streams2.sofast.tv/sofastplayout/32eb332e-f644-46e5-ad91-e55ad80d14f7_0_HLS/index.m3u8"),
    _moch("CrimeFlix",      "https://www.parsatv.com/index_files/channels/crimeflix.png", "https://dgx2snzx175pa.cloudfront.net/scheduler/scheduleMaster/391.m3u8"),
    _moch("Electric Now",   "https://www.parsatv.com/index_files/channels/electricnow.png", "https://amg01705-amg01705c1-amgplt0274.playout.now3.amagi.tv/playlist.m3u8"),
    _moch("BBC Drama IT",   "https://www.parsatv.com/index_files/channels/bbcdrama.jpg", "https://amg00793-amg00793c41-rakuten-it-5445.playouts.now.amagi.tv/playlist.m3u8"),
    _moch("Dr Who Classic", "https://www.parsatv.com/index_files/channels/bbcdrwho.jpg", "https://bbc-classicdrwho-1-us.xumo.wurl.tv/playlist.m3u8"),
    # user request 2026-07-14: 30A Classic, 24 Hour Movies, YTA TV, Brat TV, Comet TV moved
    # to the "🎬 موووی" group in persian-tv-playlist-proxy instead -- disabled here for now.
    # _moch("30A Classic",    "https://www.parsatv.com/index_files/channels/30atv2.jpg", "https://30a-tv.com/feeds/pzaz/30atvmovies.m3u8"),
    # _moch("24 Hour Movies", "https://www.parsatv.com/index_files/channels/24hourfreemovies.jpg", "https://d1j2u714xk898n.cloudfront.net/scheduler/scheduleMaster/145.m3u8"),
    # _moch("YTA TV",         "https://www.parsatv.com/index_files/channels/ytatv.png", "https://yta.unitedteleports.tv/hls/YTA-SCTE35.m3u8"),
    # _moch("Brat TV",        "https://www.parsatv.com/index_files/channels/brattv.jpg", "https://brat-samsung-us.amagi.tv/playlist.m3u8"),
    # _moch("Comet TV",       "https://www.parsatv.com/index_files/channels/comet.png", "https://fast-channels.sinclairstoryline.com/COMET/index.m3u8"),
]

MUSIC_CHANNELS = [
    _musch("PMC Royale",                    "https://cdn.jsdelivr.net/gh/Samhouston010/persian-tv@master/logos/pmcroyale.png",  "https://pmcrohls.wns.live/hls/stream.m3u8"),
    _musch("PMC (Backup)",                  "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/pmc.default.svg", "https://pmchls.wns.live/hls/stream.m3u8"),
    _musch("T2 TV",                         "https://www.parsatv.com/index_files/channels/t2tv.jpg", "https://t2hls.wns.live/hls/stream.m3u8"),
    _musch("4U TV",                         "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/4utv.default.png", "https://hls.4utv.live/hls/stream.m3u8"),
    _musch("Radio Javan TV",                "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/radiojavan.default.svg", "https://rjtvhls.wns.live/hls/stream.m3u8"),
    _musch("Avang TV",                      "https://www.parsatv.com/index_files/channels/avang.png", "https://hls.avang.live/hls/stream.m3u8"),
    _musch("Navahang TV",                   "https://i.imgur.com/YteKXJy.png",  "https://hls.navahang.live/hls/stream.m3u8"),
    _musch("Sun Music",                     "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/sunmusic.default.png", "https://hls.sunmusic.live/hls/stream.m3u8"),
    _musch("Music Channel",                 "http://media.boni-records.com/logo.png", "http://media.boni-records.com/index.m3u8"),
    _musch("Music ON TV", "https://www.lyngsat-logo.com/logo/tv/mm/music_on_tv.png", "https://stream01.willfonk.com/live_playlist.m3u8?cid=CS325&r=FHD&ccode=JP&m=d0:20:20:04:35:cc&t=0d6938cb3dcf4b79848bc1753a59daf1"),
    _musch("DELUXE MUSIC",                  "https://i.imgur.com/E65GQN9.png", "https://sdn-global-live-streaming-packager-cache.3qsdn.com/13456/13456_264_live.m3u8"),
    _musch("DELUXE MUSIC DANCE BY KONTOR",  "https://i.imgur.com/E65GQN9.png", "https://sdn-global-live-streaming-packager-cache.3qsdn.com/64733/64733_264_live.m3u8"),
    _musch("DELUXE MUSIC RAP",              "https://i.imgur.com/E65GQN9.png", "https://sdn-global-live-streaming-packager-cache.3qsdn.com/65183/65183_264_live.m3u8"),
    _musch("Zerouno Tv Music",              "https://i.imgur.com/r74lqW8.png", "https://5f22d76e220e1.streamlock.net/zerounotvmusic/zerounotvmusic/playlist.m3u8"),
    _musch("BIZ Music",                     "https://i.ibb.co/DfsCJwk/Uz-biz-music-5462.jpg", "https://stream8.cinerama.uz/1212/tracks-v1a1/mono.m3u8"),
]


def _shallow_alive(url):
    """Master 200 + #EXTM3U only — no codec/sub-manifest checks.
    ponytail: a deep check (like houston_live's is_live_video) false-positived on
    BBC/CNN/Sky News/Al Jazeera/Bloomberg/Euronews/BFM here — their masters skip the
    RESOLUTION attribute or need per-CDN session handling that a generic checker can't
    know. A shallow check is less precise but doesn't kill channels that actually work."""
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as r:
            body = r.read(2048).decode("utf-8", errors="ignore")
        return (body.startswith("#EXTM3U") and "#EXT-X-ENDLIST" not in body) or "<MPD" in body
    except Exception:
        return False


def _alive(entries, label, workers=12):
    """Drop static entries whose stream no longer even loads (dead/timeout/non-HLS
    response) — runs on every build (cron every 4h via houston_live.yml) so a link that
    dies stays out instead of lingering forever in the source list."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda e: (e, _shallow_alive(e[1])), entries))
    dead = [extinf.rsplit(",", 1)[-1] for (extinf, stream), ok in results if not ok]
    if dead:
        print(f"{label}: dropped dead — {', '.join(dead)}", flush=True)
    return [e for e, ok in results if ok]

# Logo CDN: github.com/tv-logo/tv-logos (PNG, no hotlink block)
_EC_LOGO = "https://upload.wikimedia.org/wikipedia/commons/c/c9/English_Club_TV_logo.png"
_EC_CHANNELS = [
    ("English Club TV HD", "https://dash.antik.sk/live/test_ectv_hd_1200/playlist.m3u8"),
    ("English Club TV SD", "https://stream8.cinerama.uz/1442/tracks-v1a1/mono.m3u8"),
]

_L = "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries"

# ponytail: slug from ncdn.telewebion.ir/{slug}/live/ → lb-cdn.sepehrtv.ir PNG
_SL = "https://lb-cdn.sepehrtv.ir/img/channel/"
_TELE_LOGO = {
    "tv1":            _SL+"logo/Logo1plus.png",
    "tv1plus":        _SL+"logo/Logo1plus.png",
    "tv2":            _SL+"logo/2.png",
    "tv3":            _SL+"logo/tv3-min.png",
    "tv4":            _SL+"logo/4-min.png",
    "tehran":         _SL+"logo/iribtv5_min.png",
    "varzesh":        _SL+"VarzeshTV300.png",
    "sport1":         _SL+"VarzeshTV300.png",
    "sport2":         _SL+"VarzeshTV300.png",
    "sport3":         _SL+"VarzeshTV300.png",
    "sport4":         _SL+"VarzeshTV300.png",
    "ofogh":          _SL+"ofogh.png",
    "amouzesh":       _SL+"logo/Amoozesh_1402-min.png",
    "irinn":          _SL+"logo/khabar-min.png",
    "irinn2":         _SL+"logo/khabar-min.png",
    "nasim":          _SL+"logo/nasim-min.png",
    "namayesh":       _SL+"logo/namayesh-min.png",
    "mostanad":       _SL+"logo/mostanad-min.png",
    "ifilm":          _SL+"event/channel_logo/Ifilm.png",
    "quran":          _SL+"quarnlogo.png",
    "salamat":        _SL+"logo/salamat-min.png",
    "pooya":          _SL+"logo/koodak_0c3b8f58fc9cf93bfb151d9400c8f795.png",
    "omid":           _SL+"logo/omido-min.png",
    "sepehr":         _SL+"logo/sepehr_liveirib.png",
    "faratar":        _SL+"uhd_4k.png",
    "abadan":         _SL+"abadan.png",
    "aftab":          _SL+"aftab_01.png",
    "atrak":          _SL+"logo/atrak-min.png",
    "eshragh":        _SL+"eshragh.png",
    "esfahan":        _SL+"esfahan.png",
    "nesfejahan":     _SL+"esfahan.png",
    "alborz":         _SL+"logo/alborz_1402_.png",
    "ilam":           _SL+"ilam.png",
    "baran":          _SL+"baran.png",
    "jahanbin":       _SL+"logo/shahrekord__jahanbin-min.png",
    "khavaran":       _SL+"khorasanjonoobi.png",
    "khorasanrazavi": _SL+"KHORASANRAZAVI.png",
    "khalijefars":    _SL+"khalijefars.png",
    "khoozestan":     _SL+"khoozestan1.jpg",
    "dena":           _SL+"dena.png",
    "sabalan":        _SL+"ardebil.png",
    "semnan":         _SL+"logo/semnan-02.png",
    "sahand":         _SL+"sahand.png",
    "fars":           _SL+"fars.png",
    "qazvin":         _SL+"qazvin.png",
    "mahabad":        _SL+"mahabad.png",
    "hamoon":         _SL+"hamoon.png",
    "kordestan":      _SL+"kordestan1.png",
    "taban":          _SL+"taban.png",
    "kawthar":        _SL+"logo/alkowsar.png",
    "alalam":         _SL+"logo/alalam-02.png",
    "presstv":        _SL+"logo/presstv.png",
    "sabz":           _SL+"Golestan150.png",
    # channels found in extended Sepehr list
    "iribu":          _SL+"rooyatv.png",
    "sarbedaran":     _SL+"logo/sarbedaran1.png",
    "labbayk":        _SL+"shabake%20labeik%20130%20130.png",
    "habib":          _SL+"habib300-min.png",
    "golkhane":       _SL+"event/logo/golkhanelogo.png",
    "makran":         _SL+"logo/makran.png",
    "ara":            _SL+"shirran.png",
    "sina":           _SL+"HAMEDAN.png",
    "velayat":        "https://lb-cdn.sepehrtv.ir/img/news/velayat_630b3da2e98b1.png",
    "palestine":      _SL+"palestine_.png",
    "nesfejahan":     _SL+"logo/nesfejahan.png",
    "irinn2":         "https://lb-cdn.sepehrtv.ir/img/news/irinn2_64328471ba6b6.png",
    "tv1plus":        _SL+"logo/1.png",
}
_TELE_SLUG_RE = re.compile(r"telewebion\.ir/([^/]+)/live/")
_TW_WORKER = os.environ.get("TW_WORKER", "https://tw-relay.samhouston010.workers.dev").rstrip("/")

def _patch_tele_logo(extinf, stream):
    m = _TELE_SLUG_RE.search(stream)
    if not m:
        return extinf
    logo = _TELE_LOGO.get(m.group(1))
    if not logo:
        return extinf
    return re.sub(r'tvg-logo="[^"]*"', f'tvg-logo="{logo}"', extinf)

# 2026-10-01 (owner: "اون پلی لیست هم فریز داره"): sepehr.m3u's تلوبیون entries are a direct
# ncdn.telewebion.ir live playlist -- 1800 segments (~325 KB) re-polled every 2 s, too heavy for a
# weak link (root cause fixed the same day for Persiana's own server, see
# persiana-overlay/tw_proxy.py on the Oracle box). Route them through that same trimming proxy
# instead, and add catchup="shift" so players that support it (TiviMate, GSE) can time-shift into
# the last 2 days via tw_proxy's own utc-aware /tw/<ch>/master.m3u8 route.
# Token is a dedicated public-playlist device token (not the owner's own device token), read from the
# TELEWEBION_PROXY_TOKEN repo secret (GitHub Actions env var) -- never written into this source file.
_S = "https://tvpnlogopeu.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/"
_SU = "https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/"
_P = "https://images.pluto.tv/channels/"

# 2026-10-02: DRM-free channels from the owner-supplied ALMehdaly/AHMED lists (clearkey/DRM entries skipped), only those answering HTTP 200.
ARABIC_CHANNELS = [
    ('Asharq News Channel', 'https://raw.github.com/ALMehdaly/picon/TV/AsharqNews.png', 'https://svs.itworkscdn.net/bloomberarlive/bloomberg.smil/playlist_dvr.m3u8'),
    ('Al Arabiya FHD', 'https://raw.github.com/ALMehdaly/picon/TV/AlArabiya.png', 'https://live.alarabiya.net/alarabiapublish/alarabiya_1080p/chunks.m3u8'),
    ('Sky News Arabia', 'https://raw.github.com/ALMehdaly/picon/TV/SkyNewsArabia.png', 'https://stream.skynewsarabia.com/ott/ott.m3u8'),
    ('Al Jazeera HD', 'https://i.imgur.com/DMg5VRh.png', 'https://live-hls-aja-ak.getaj.net/AJA/index.m3u8'),
    ('Al Jazeera HD', 'https://i.imgur.com/DMg5VRh.png', 'https://live-hls-web-aja-gcp.thehlive.com/AJA/index.m3u8'),
    ('Al Jazeera 2 HD', 'https://i.imgur.com/DMg5VRh.png', 'https://live-hls-web-aja2-gcp.thehlive.com/AJA2/index.m3u8'),
    ('Al Jazeera Mubasher HD', 'https://i.imgur.com/LK875fY.png', 'https://live-hls-web-ajm.getaj.net/AJM/index.m3u8'),
    ('BBC Arabic HD', 'https://i.imgur.com/3EKvZCD.png', 'https://vs-hls-pushb-ww.live.cf.md.bbci.co.uk/x=4/i=urn:bbc:pips:service:bbc_arabic_tv/t=3840/v=pv14/b=5070016/main.m3u8'),
    ('AL Mashhad HD', 'https://i.imgur.com/MNB0ppx.png', 'https://fastly.live.brightcove.com/6385343550112/ap-south-1/6313884884001/eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJob3N0IjoiaWR2d3RnLmVncmVzcy5qYXYzemwiLCJhY2NvdW50X2lkIjoiNjMxMzg4NDg4NDAwMSIsImVobiI6ImZhc3RseS5saXZlLmJyaWdodGNvdmUuY29tIiwiaXNzIjoiYmxpdmUtcGxheWJhY2stc291cmNlLWFwaSIsInN1YiI6InBhdGhtYXB0b2tlbiIsImF1ZCI6WyI2MzEzODg0ODg0MDAxIl0sImp0aSI6IjYzODUzNDM1NTAxMTIifQ.OXCUOblTM-ZkjiyDxPav01or3H6GE5cbGOp1qXlLERk/playlist-hls-dvr.m3u8'),
    ('RT Arabic HD', 'https://i.imgur.com/gwvFJyj.png', 'https://rt-arb.rttv.com/live/rtarab/playlist.m3u8'),
    ('DW Arabia HD', 'https://i.imgur.com/lRUGXdU.png', 'https://dwamdstream103.akamaized.net/hls/live/2015526/dwstream103/stream05/streamPlaylist.m3u8'),
    ('Kuwait News', 'https://raw.github.com/ALMehdaly/picon/TV/KuwaitNews.png', 'https://kwtsplta.cdn.mangomolo.com/kb/smil:kb.stream.smil/chunklist_b8000000_t64MTA4MHA=.m3u8'),
    ('CNBC Arabiya', 'https://raw.github.com/ALMehdaly/picon/TV/CNBCArabiya.png', 'https://cnbc-live.akamaized.net/cnbc/master.m3u8'),
    ('AL Arabiya Business', 'https://raw.github.com/ALMehdaly/picon/TV/ALArabiyaBusiness.png', 'https://live.alarabiya.net/alarabiapublish/aswaaq.smil/playlist.m3u8'),
    ('Al Arabiya HD  sh', 'https://i.imgur.com/Ue2VZLn.png', 'https://shd-gcp-live.lg.mncdn.com/live/bitmovin-alarabiya/7f90de73d777d04f3dada92f90d35c44/index.m3u8'),
    ('Al Hadath HD sh', 'https://i.imgur.com/rZy3Sxq.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-hadath/2ff87ec4c2f3ede35295a20637d9f8fd/index.m3u8'),
    ('BBC news skygo', 'https://i.imgur.com/vSz2WEp.png', 'https://cdn4.skygo.mn/live/disk1/BBC_News/HLSv3-FTA/BBC_News.m3u8'),
    ('Saudi TV HD', 'https://i.imgur.com/LCp0hUL.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-saudi-tv/2ad66056b51fd8c1b624854623112e43/index.m3u8'),
    ('Saudi ALAAN', 'https://imgur.com/sEOjApe.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-ksa-now/71ed3aa814c643306c0a8bc4fcc7d17f/index.m3u8'),
    ('SBC HD', 'https://i.imgur.com/xngS0N1.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-sbc/90e09c0c28db26435799b4a14892a167/index.m3u8'),
    ('Thikrayat HD', 'https://i.imgur.com/KNx4V2X.png', 'https://thikrayat-tv-prod-dub-enc.edgenextcdn.net/out/v1/ef87956651694f4ba2ccc16e852dbb95/index.m3u8'),
    ('Al Thaqafeya HD', 'https://i.imgur.com/OzLfkl4.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-thaqafeyyah/28c0d2a20dbf1dc049ce15d3973f494b/index.m3u8'),
    ('MBC1 m', 'https://raw.github.com/ALMehdaly/picon/TV/MBC1.png', 'https://shd-gcp-live.lg.mncdn.com/live/bitmovin-mbc-1/15cf99af5de54063fdabfefe66adc075/index.m3u8'),
    ('MBC Bollywood HD', 'https://i.imgur.com/qEAgd1p.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-bollywood/546eb40d7dcf9a209255dd2496903764/index.m3u8'),
    ('Wanasah HD', 'https://i.imgur.com/mCJ8GAA.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-wanasah/13e82ea6232fa647c43b26e8a41f173d/index.m3u8'),
    ('MBC Gaming', 'https://raw.github.com/ALMehdaly/picon/TV/MBCgaming.png', 'https://shls-live-enc.edgenextcdn.net/out/v1/8ae5c35ffc5247a58e71a5c86dd31ad6/index.m3u8'),
    ('Bigtime+', 'https://raw.github.com/ALMehdaly/picon/TV/Bigtime+.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-big-time-plus/924283f994779a311c1389698ff7e736/index.m3u8'),
    ('SHAHID LIVE 4 HD', 'https://shahid.mbc.net/mediaObject/shahidlogo/light/Shahid_logo_light/original/Shahid_logo_light.png?height=178&width=auto&croppingPoint=mc&type=webp', 'https://live-event-4-enc.edgenextcdn.net/out/v1/de16bd22e8854f80b0a6cd6815bacc14/index.m3u8'),
    ('Al Wousta from Al Dhaid HD', 'https://i.imgur.com/OK3yj5F.png', 'https://svs.itworkscdn.net/alwoustalive/alwoustatv.smil/playlist.m3u8'),
    ('Sharqiya from Kalba HD', 'https://i.imgur.com/LDJASwK.png', 'https://svs.itworkscdn.net/kablatvlive/kabtv1.smil/playlist.m3u8'),
    ('Qatar TV HD', 'https://i.imgur.com/SAcokdv.png', 'https://qatartv.akamaized.net/hls/live/20000609/qtv1/master.m3u8'),
    ('Qatar 2 HD', 'https://i.imgur.com/SI0P46a.png', 'https://qatartv.akamaized.net/hls/live/20000611/qtv2/master.m3u8'),
    ('Al Rayyan HD', 'https://i.imgur.com/0Mngts9.png', 'https://alrayyancdn.vidgyor.com/pub-noalrayy3pwz0l/liveabr/pub-noalrayy3pwz0l/live_1080p/chunks_dvr.m3u8'),
    ('Al Rayyan Al Qadeem HD', 'https://i.imgur.com/qf0ibZ2.png', 'https://alrayyancdn.vidgyor.com/pub-nooldraybinbdh/liveabr/pub-nooldraybinbdh/live_1080p/chunks_dvr.m3u8'),
    ('Oman TV General', 'https://i.imgur.com/aksGvQq.png', 'https://partneta.cdn.mgmlcdn.com/omantv/smil:omantv.stream.smil/chunklist_b4500000.m3u8'),
    ('Alrai HD', 'https://i.imgur.com/h9UwGar.png', 'https://svs.itworkscdn.net/alraitvlive/alraitv.smil/playlist.m3u8'),
    ('Bahrain HD', 'https://i.imgur.com/Gbra6fM.png', 'https://5c7b683162943.streamlock.net/live/ngrp:bahraintvmain_all/playlist.m3u8'),
    ('ZooMoo HD', 'https://i.imgur.com/246vm7R.png', 'https://zoomoo-samsungau.amagi.tv/playlist1080p.m3u8'),
    ('FIFA+', 'https://i.imgur.com/JeUlOGA.png', 'https://shls-live-enc.edgenextcdn.net/out/v1/b0e399f5d80a4f5a84167830f4baea38/index.m3u8'),
    ('Oman TV Sport HD', 'https://i.imgur.com/JeUlOGA.png', 'https://partneta.cdn.mgmlcdn.com/omsport/smil:omsport.stream.smil/chunklist_b4500000.m3u8'),
    ('Bahrain Sports 1 HD', 'https://i.imgur.com/pGR9hI7.png', 'https://5c7b683162943.streamlock.net/live/ngrp:sportsone_all/playlist.m3u8'),
    ('alrai', '', 'https://svs.itworkscdn.net/alraitvlive/alraitv.smil/alraitv_source_chunks.m3u8'),
    ('alhadath', '', 'https://shls-hadath-prod-dub.shahid.net/out/v1/0e1a306399c346faac4226aa0858f99b/index.m3u8'),
    ('Sharjah TV 2', '', 'https://svs.itworkscdn.net/smc2live/smc2tv.smil/playlist.m3u8'),
    ('aljazeera', '', 'https://live-hls-web-aja.getaj.net/AJA/index.m3u8'),
    ('alarabiya', '', 'https://av.alarabiya.net/alarabiapublish/alarabiya.smil/playlist.m3u8'),
    ('skynews arabia', '', 'https://stream.skynewsarabia.com/hls/sna.m3u8'),
    ('FR 24 AR', '', 'https://static.france24.com/live/F24_AR_HI_HLS/live_web.m3u8'),
    ('almayaden', '', 'https://mdnlv.cdn.octivid.com/almdn/smil:mpegts.stream.smil/gmswf.m3u8'),
    ('abc news live', '', 'https://abcnews-streams.akamaized.net/hls/live/2023569/abcnews10/master.m3u8'),
    ('abc news live', '', 'https://abcnews-streams.akamaized.net/hls/live/2023569-b/abcnews10/master.m3u8'),
    ('France 24 en', '', 'https://static.france24.com/live/F24_EN_HI_HLS/live_web.m3u8'),
    ('mtv LEB', '', 'https://clvod.itworkscdn.net/mtvvod/smil:itwfcdn/mtvlebanon/1140335-WL1815w9C601Qf6.smil/playlist.m3u8'),
    ('DW en', '', 'https://dwamdstream102.akamaized.net/hls/live/2015525/dwstream102/index.m3u8'),
    ('DW ar', '', 'https://dwamdstream103.akamaized.net/hls/live/2015526/dwstream103/index.m3u8'),
    ('DW it', '', 'https://dwamdstream104.akamaized.net/hls/live/2015530/dwstream104/index.m3u8'),
    ('DW gr', '', 'https://dwamdstream105.akamaized.net/hls/live/2015531/dwstream105/index.m3u8'),
    ('DW gr 2', '', 'https://dwamdstream106.akamaized.net/hls/live/2017965/dwstream106/index.m3u8'),
    ('DW en FHD', '', 'https://dwamdstream102.akamaized.net/hls/live/2015525/dwstream102/stream05/streamPlaylist.m3u8'),
    ('DW it FHD', '', 'https://dwamdstream104.akamaized.net/hls/live/2015530/dwstream104/stream05/streamPlaylist.m3u8'),
    ('Al Sharqiya', '', 'http://ns8.indexforce.com:1935/home/mystream/playlist.m3u8'),
    ('Qatar 2 HD', '', 'https://qatartv.akamaized.net/hls/live/2026574/qtv2/master.m3u8'),
    ('Qatar 2 HD b', '', 'https://qatartv.akamaized.net/hls/live/2026574-b/qtv2/master.m3u8'),
    ('alarabiya FM', '', 'https://fm.alarabiya.net/fm/myStream/playlist.m3u8'),
    ('FR 24 AR', '', 'http://static.france24.com/live/F24_AR_LO_HLS/live_web.m3u8'),
    ('BLOOMBERG  HD', '', 'https://liveprodeuwest.akamaized.net/eu1/Channel-EUTVqvs-AWS-ireland-1/Source-EUTVqvs-1000-1_live.m3u8'),
    ('BBC FOOD', '', 'https://service-stitcher.clusters.pluto.tv/v1/stitch/embed/hls/channel/5fb5844bf5514d0007945bda/master.m3u8?deviceId=channel&deviceModel=web&deviceVersion=1.0&appVersion=1.0&deviceType=rokuChannel&deviceMake=rokuChannel&deviceDNT=1&advertisingId=channel&embedPartner=rokuChannel&appName=rokuchannel&is_lat=1&bmodel=bm1&content=channel&platform=web&tags=ROKU_CONTENT_TAGS&coppa=false&content_type=livefeed&rdid=channel&genre=ROKU_ADS_CONTENT_GENRE&content_rating=ROKU_ADS_CONTENT_RATING&studio_id=viacom&channel_id=channel'),
    ('alrayyan', '', 'https://svs.itworkscdn.net/alrayyanlive/alrayyan.smil/playlist.m3u8'),
    ('alrayyan qadeem', '', 'https://svs.itworkscdn.net/alrayyanqadeemlive/alrayyanqadeem.smil/playlist.m3u8'),
    ('OTV', '', 'https://svs.itworkscdn.net/otvlebanonlive/otv.smil/playlist.m3u8'),
    ('SYRIA TV', '', 'https://svs.itworkscdn.net/syriatvlive/syriatv.smil/playlist.m3u8'),
    ('BLOOMBERG TV', '', 'http://ciner.daioncdn.net/bloomberght/bloomberght_720p.m3u8'),
    ('Redbull TV', '', 'https://rbmn-live.akamaized.net/hls/live/590964/BoRB-AT/master_1660.m3u8'),
    ('aljazeera FHD', '', 'https://live-hls-web-aja.getaj.net/AJA/01.m3u8'),
    ('KSA thikrayat-tv', 'https://shahid.mbc.net/mediaObject/2828a599-b458-433a-ad8e-0c26114c7cf4?height=auto&width=288&croppingPoint=&version=1&type=avif', 'https://shd-gcp-live.lg.mncdn.com/live/bitmovin-thikrayat/8cfa8fe0c96275735745b89c683b27e3/index.m3u8'),
]

# owner 2026-10-19: these two (TMT, Ilm va Tabiat) are dead on the mirror host that serves the rest (404) and the
# official https://live.teleradiocom.tj/ domain is unreachable (TLS handshake times out from both this PC and the
# Oracle server) -- 12 of the state broadcaster's 14 channels confirmed live via the http mirror, not liveness-filtered
# here (same reasoning as CRIME_CHANNELS/MBC_HD_CHANNELS: GitHub runner IPs may answer differently than real devices).
TAJIKISTAN_CHANNELS = [
    ('Tojikiston', 'https://i.imgur.com/sEXCFNk.png', 'http://185.121.1.163:8083/Tojikiston/index.m3u8'),
    ('Dushanbe HD', 'https://i.imgur.com/WWPIziG.png', 'http://185.121.1.163:8083/DushanbeHD/index.m3u8'),
    ('Jahonnamo', 'https://i.imgur.com/ffqdD8W.png', 'http://185.121.1.163:8083/Jahonnamo/index.m3u8'),
    ('Safina', 'https://i.imgur.com/Ho2vKZJ.png', 'http://185.121.1.163:8083/Safina/index.m3u8'),
    ('Sinamo', 'https://i.imgur.com/W2qz5a4.png', 'http://185.121.1.163:8083/Sinamo/index.m3u8'),
    ('Sugd', 'https://i.imgur.com/YzkwTHb.png', 'http://185.121.1.163:8083/Sugd/index.m3u8'),
    ('Kulob', 'https://i.imgur.com/AFgEYFp.png', 'http://185.121.1.163:8083/Kulob/index.m3u8'),
    ('Bahoriston', 'https://i.imgur.com/Dacai5z.png', 'http://185.121.1.163:8083/Bahoriston/index.m3u8'),
    ('Sayohi', 'https://i.imgur.com/lAkMrtr.png', 'http://185.121.1.163:8083/Sayohi/index.m3u8'),
    ('Badakhshon', 'https://i.imgur.com/iK6AmkZ.png', 'http://185.121.1.163:8083/Badakhshon/index.m3u8'),
    ('Khatlon', 'https://i.imgur.com/X4xVpBj.png', 'http://185.121.1.163:8083/Khatlon/index.m3u8'),
    ('Futbol', 'https://i.imgur.com/RngmCDn.png', 'http://185.121.1.163:8083/FootballHD/index.m3u8'),
]

# owner 2026-10-19: all 34 from iptv-org's country list confirmed live (200/301/302, real HLS) via cinerama.uz /
# biztv.media -- no dead ones to drop this time, unlike Tajikistan.
UZBEKISTAN_CHANNELS = [
    ('Aqlvoy', 'https://i.imgur.com/ekF5cAi.png', 'https://stream8.cinerama.uz/1205/tracks-v1a1/mono.m3u8'),
    ('BIZ Cinema', 'https://biztv.uz/static/media/biz-cinema.286b83dc.png', 'https://fl.biztv.media/cinema_720_EMfSyXgoRdiIHgldXTZICucKTIeCKO/index.m3u8'),
    ('BIZ Music', 'https://i.ibb.co/DfsCJwk/Uz-biz-music-5462.jpg', 'https://fl.biztv.media/music_720_QAKpGmVUjaPApCNjpsgBxrdqNihAkl/index.m3u8'),
    ('BIZ TV', 'https://biztv.uz/static/media/logo.5f993187.png', 'https://fl.biztv.media/biz_tv_720_uni8jhub4h8fub4idejswh8dh3j94finbu4nidj39inwsj92in3d/index.m3u8'),
    ('Bolajon', 'https://i.imgur.com/s7o0ifu.png', 'https://stream8.cinerama.uz/1007/playlist.m3u8'),
    ('Cheksiz TV', 'https://i.imgur.com/f7hHmmR.jpeg', 'https://fl.biztv.media/cheksiz_tv_480_unif7hujidth7f4du83jrhuid3k94j8hfj8d93eubych8eju93n4ubt/tracks-v1a1/mono.m3u8'),
    ('Dasturxon TV', 'https://i.imgur.com/APM2ej5.jpeg', 'https://stream8.cinerama.uz/1206/tracks-v1a1/playlist.m3u8'),
    ("Dunyo bo'ylab", 'https://i.imgur.com/KArB5U6.png', 'https://stream8.cinerama.uz/1006/tracks-v1a1/playlist.m3u8'),
    ("Farg'ona MTRK", 'https://i.imgur.com/RYjQOfo.jpeg', 'https://stream8.cinerama.uz/1458/tracks-v1a1/mono.m3u8'),
    ('FTV', 'https://i.imgur.com/7lpISyN.jpg', 'https://stream8.cinerama.uz/1018/playlist.m3u8'),
    ('Futbol TV', 'https://i.ibb.co/h1gQSkbB/Futbol-TV.png', 'http://stream3.cinerama.uz/1010/tracks-v1a1/mono.m3u8'),
    ('Kinoteatr', 'https://i.imgur.com/emH1BgC.png', 'https://stream8.cinerama.uz/1009/tracks-v1a1/playlist.m3u8'),
    ("Madaniyat va ma'rifat", 'https://i.imgur.com/eeNLXCP.png', 'https://stream8.cinerama.uz/1005/tracks-v1a1/playlist.m3u8'),
    ('Mahalla', 'https://i.imgur.com/GtABiJI.png', 'https://stream8.cinerama.uz/1013/tracks-v1a1/playlist.m3u8'),
    ('Makon TV', 'https://i.imgur.com/vCc0ED1.png', 'https://stream8.cinerama.uz/1497/tracks-v1a1/mono.m3u8'),
    ('Milliy', 'https://i.imgur.com/v4FBm26.png', 'https://stream8.cinerama.uz/1014/tracks-v1a1/playlist.m3u8'),
    ('MiMi TV', 'https://i.imgur.com/NmQglPa.png', 'https://fl.biztv.media/MiMiTV_720/playlist.m3u8'),
    ('Muz TV Uzbekistan', 'https://s8.vcdn.biz/static/f/6010782281/image.jpg', 'https://stream8.cinerama.uz/1063/tracks-v1a1/mono.m3u8'),
    ('MY5', 'https://i.imgur.com/bjlzu5k.png', 'https://stream8.cinerama.uz/1217/tracks-v1a1/playlist.m3u8'),
    ('Navo', 'https://i.imgur.com/7dZ64y9.png', 'https://stream8.cinerama.uz/1008/tracks-v1a1/playlist.m3u8'),
    ('Navoiy MTRK', 'https://i.imgur.com/qa4VlYh.png', 'https://stream8.cinerama.uz/1460/tracks-v1a1/mono.m3u8'),
    ('Nurafshon TV', 'https://i.imgur.com/MMdNyBU.jpeg', 'https://stream8.cinerama.uz/1220/tracks-v1a1/mono.m3u8'),
    ("O'zbekiston 24", 'https://i.imgur.com/VRFhKbw.png', 'https://stream8.cinerama.uz/1011/tracks-v1a1/playlist.m3u8'),
    ("O'zbekiston", 'https://i.imgur.com/QUIIhTD.png', 'https://stream8.cinerama.uz/1001/tracks-v1a1/playlist.m3u8'),
    ("O'zbekiston Tarixi", 'https://i.imgur.com/iTTd3Ir.png', 'https://stream8.cinerama.uz/1209/tracks-v1a1/playlist.m3u8'),
    ('Qaraqalpaqstan', 'https://i.imgur.com/G3qrUJh.png', 'https://stream8.cinerama.uz/1467/playlist.m3u8'),
    ('Renessans TV', 'https://i.imgur.com/cVlcqCX.png', 'https://stream8.cinerama.uz/1221/tracks-v1a1/playlist.m3u8'),
    ('Sevimli TV', 'https://i.imgur.com/iMwzRlr.png', 'https://stream8.cinerama.uz/1017/tracks-v1a1/playlist.m3u8'),
    ('Sport', 'https://i.imgur.com/2WJE9CM.png', 'https://stream8.cinerama.uz/1004/tracks-v1a1/mono.m3u8'),
    ('Taraqqiyot TV', 'https://i.imgur.com/V3rtPEl.jpg', 'https://stream8.cinerama.uz/1204/tracks-v1a1/mono.m3u8'),
    ('Toshkent', 'https://i.imgur.com/Z9R4nZg.png', 'https://stream8.cinerama.uz/1003/tracks-v1a1/playlist.m3u8'),
    ('UzReport TV', 'https://i.imgur.com/Bch2RHc.jpg', 'https://stream8.cinerama.uz/1015/tracks-v1a1/playlist.m3u8'),
    ('Yoshlar', 'https://i.imgur.com/s4xfUSx.png', 'https://stream8.cinerama.uz/1002/tracks-v1a1/playlist.m3u8'),
    ("Zo'r TV", 'https://i.imgur.com/NuzyhVM.png', 'https://stream8.cinerama.uz/1016/tracks-v1a1/mono.m3u8'),
]

# owner 2026-10-19: Kazakhstan -- most of kaztrk.kz/fs.uplink.kz 403'd on plain curl (token/IP-locked, Referer/UA didn't
# help either), dropped. Kept only the 18 that returned a real 200 (several duplicated via the unauthenticated
# stream.mcquack.net mirror).
KAZAKHSTAN_CHANNELS = [
    ('31 Kanal', 'https://31.kz/noimage.png', 'http://stream.mcquack.net/388/index.m3u8'),
    ('Abai TV', 'https://i.imgur.com/Nw2R7Dq.png', 'https://abaitv-stream.qazcdn.com/abaitv/abaitv/playlist.m3u8'),
    ('Alau TV', 'https://i.imgur.com/gK6ZRzp.png', 'https://otv.wotom.net/alau/stream.m3u8'),
    ('Astana TV', 'https://upload.wikimedia.org/wikipedia/en/7/7b/Astana_TV_Logo.png', 'http://stream.mcquack.net/28/index.m3u8'),
    ('Balapan HD', 'https://vote.rtrk.kz/img/balapan-logo.png', 'https://balapantv-stream.qazcdn.com/balapantv/balapantv/playlist.m3u8'),
    ('Channel 7 (Kazakhstan)', 'https://i.imgur.com/LebKU09.png', 'http://stream.mcquack.net/27/index.m3u8'),
    ('Jibek Joly HD', 'https://i.imgur.com/SqyXtgK.png', 'https://stream.qazcdn.net/ex6r514/jjtv/playlist.m3u8'),
    ('KTK', 'https://i.imgur.com/BurrNTo.png', 'http://stream.mcquack.net/26/index.m3u8'),
    ('KTK HD', 'https://i.imgur.com/BurrNTo.png', 'http://89.218.30.37/ktklive/live.hq/playlist.m3u8'),
    ('NTK', 'https://i.imgur.com/hHSCH4L.png', 'http://stream.mcquack.net/389/index.m3u8'),
    ('Qazaqstan', 'https://i.imgur.com/oI8g396.png', 'https://fs.uplink.kz/qazaqstan/mono.m3u8?token=onlinetv'),
    ('Qazaqstan HD', 'https://i.imgur.com/oI8g396.png', 'http://stream.mcquack.net/71/index.m3u8'),
    ('Qazaqstan International', 'https://cdn.qazaqstan.tv/qazaqstan.png?w=420&h=196&format=png&resize=aspectfill&g=centeralt=', 'https://stream8.cinerama.uz/1431/tracks-v1a1/mono.m3u8'),
    ('Rika TV', 'https://i.imgur.com/KJHWZ3B.png', 'https://live-rikatv.cdnvideo.ru/rikatv/rikatv_tcode.sdp/playlist.m3u8'),
    ('Silk Way', 'https://i.imgur.com/SJNDksF.png', 'https://hlspackager.akamaized.net/live/DB/SILKWAY/SILKWAY/SILKWAY.m3u8'),
    ('Silk Way Cinema', 'https://www.cableman.ru/sites/default/files/Silk-way-CINEMA.png', 'https://stream.qazcdn.net/ex6r514/silkwaycinema/index.m3u8'),
    ('TDK 42', 'https://i.imgur.com/iVhdcS7.png', 'https://live-tdk42kz.cdnvideo.ru/tdk42kz/tdk42kz_720.smil/playlist.m3u8'),
    ('Ulytau', 'https://i.imgur.com/jTL6TvC.png', 'https://ulytau.tv/hls/master.m3u8'),
]

# owner 2026-10-19: Mongolia -- almost entirely DASH (.mpd) from skygo.mn (Media3/ExoPlayer, which this app uses,
# auto-detects DASH by extension, same as HLS). All confirmed 200 on the manifest URL. Dropped one 404 (DreamTV) and
# one mislabeled French entry (TV5Monde) that iptv-org listed under .mn by mistake.
MONGOLIA_CHANNELS = [
    ('AsianBox', 'https://www.mongolsat.mn/assets/img/channel/910.png', 'https://cdn4.skygo.mn/live/disk1/AsianBOX/DASH-FTA/AsianBOX.mpd'),
    ('Bloomberg TV Mongolia', 'https://www.mongolsat.mn/assets/img/channel/44.png', 'https://cdn4.skygo.mn/live/disk1/BloombergMon/DASH-FTA/BloombergMon.mpd'),
    ('C1', 'https://www.mongolsat.mn/assets/img/channel/11.png', 'https://cdn4.skygo.mn/live/disk1/C1/DASH-FTA/C1.mpd'),
    ('Central TV (Mongolia)', 'https://www.mongolsat.mn/assets/img/channel/7.png', 'https://cdn4.skygo.mn/live/disk1/Ekh_Oron/DASH-FTA/Ekh_Oron.mpd'),
    ('Channel 11 (Mongolia)', 'https://i.imgur.com/GztOajC.png', 'https://cdn4.skygo.mn/live/disk1/Channel11/DASH-FTA/Channel11.mpd'),
    ('Cinema (Mongolia)', 'https://www.mongolsat.mn/assets/img/channel/914.png', 'https://cdn4.skygo.mn/live/disk1/CinemaTV/DASH-FTA/CinemaTV.mpd'),
    ('CNBC Mongolia', 'https://cnbc.mn/_next/image?url=%2F_next%2Fstatic%2Fmedia%2F07.5c42b114.png&w=828&q=75', 'https://cdn4.skygo.mn/live/disk1/CNBC/HLSv3-FTA/CNBC.m3u8'),
    ('Eagle News', 'https://www.mongolsat.mn/assets/img/channel/13.png', 'https://cdn4.skygo.mn/live/disk1/Eagle/DASH-FTA/Eagle.mpd'),
    ('Edutainment TV', 'https://www.mongolsat.mn/assets/img/channel/8.png', 'https://cdn4.skygo.mn/live/disk1/Education/DASH-FTA/Education.mpd'),
    ('ETV (Mongolia)', 'https://upload.wikimedia.org/wikipedia/en/thumb/4/4a/ETV_Mongolia_logo.png/960px-ETV_Mongolia_logo.png', 'https://cdn4.skygo.mn/live/disk1/ETV/DASH-FTA/ETV.mpd'),
    ('Global TV (Mongolia)', 'https://i.imgur.com/Es5FX4z.png', 'https://cdn4.skygo.mn/live/disk1/GlobalTV/DASH-FTA/GlobalTV.mpd'),
    ('GTV (Mongolia)', 'https://i.imgur.com/z18PSIo.png', 'https://cdn4.skygo.mn/live/disk1/GTV/DASH-FTA/GTV.mpd'),
    ('Malchin TV', 'https://www.mongolsat.mn/assets/img/channel/12.png', 'https://cdn4.skygo.mn/live/disk1/Malchin/DASH-FTA/Malchin.mpd'),
    ('MN+', 'https://new.skytel.mn/uploads/channel/mn-676145a957d06.jpeg', 'https://cdn4.skygo.mn/live/disk1/MNplus91/HLSv3-FTA/MNplus91.m3u8'),
    ('MNB', 'https://i.imgur.com/RdRd0to.png', 'https://cdn4.skygo.mn/live/disk1/MNB/DASH-FTA/MNB.mpd'),
    ('MNB Mongoliin Medee', 'https://www.mongolsat.mn/assets/img/channel/21.png', 'https://cdn4.skygo.mn/live/disk1/MNB2/DASH-FTA/MNB2.mpd'),
    ('MNB Sport', 'https://i.imgur.com/z854PC3.png', 'https://live.mnb.mn/hls/mnb_sport.stream.m3u8'),
    ('MNB World', 'https://www.mongolsat.mn/assets/img/channel/22.png', 'https://cdn4.skygo.mn/live/disk1/MNB_World/DASH-FTA/MNB_World.mpd'),
    ('Mongolian News Channel', 'https://www.mongolsat.mn/assets/img/channel/25.png', 'https://cdn4.skygo.mn/live/disk1/MNCTV/DASH-FTA/MNCTV.mpd'),
    ('MovieBox', 'https://www.mongolsat.mn/assets/img/channel/909.png', 'https://cdn4.skygo.mn/live/disk1/Moviebox/DASH-FTA/Moviebox.mpd'),
    ('NTV (Mongolia)', 'https://www.mongolsat.mn/assets/img/channel/10.png', 'https://cdn4.skygo.mn/live/disk1/NTVHD/DASH-FTA/NTVHD.mpd'),
    ('ONTV', 'https://i.imgur.com/EzODUBO.png', 'https://cdn4.skygo.mn/live/disk1/ONTV/DASH-FTA/ONTV.mpd'),
    ('Parliament TV (Mongolia)', 'https://i.imgur.com/OD7YKuz.jpeg', 'https://cdn4.skygo.mn/live/disk1/Parlament/DASH-FTA/Parlament.mpd'),
    ('SBN', 'https://www.mongolsat.mn/assets/img/channel/14.png', 'https://cdn4.skygo.mn/live/disk1/SBN/DASH-FTA/SBN.mpd'),
    ('Seven Channel', 'https://i.imgur.com/9Ld5ATz.png', 'https://xykt-fix.github.io/liveh42-syhtv-mn/7Channel_HD/03.m3u8'),
    ('Soyon Gegeeruulegch TV', 'https://i.imgur.com/iBZVvtW.png', 'https://cdn4.skygo.mn/live/disk1/SoyonGegeeruulegch/DASH-FTA/SoyonGegeeruulegch.mpd'),
    ('Star TV (Mongolia)', 'https://www.mongolsat.mn/assets/img/channel/15.png', 'https://cdn4.skygo.mn/live/disk1/Star/DASH-FTA/Star.mpd'),
    ('Suld TV', 'https://www.mongolsat.mn/assets/img/channel/20.png', 'https://cdn4.skygo.mn/live/disk1/SuldTV/DASH-FTA/SuldTV.mpd'),
    ('TenGer TV', 'https://www.mongolsat.mn/assets/img/channel/17.png', 'https://cdn4.skygo.mn/live/disk1/VTV/DASH-FTA/VTV.mpd'),
    ('TM TV (Mongolia)', 'https://www.mongolsat.mn/assets/img/channel/19.png', 'https://cdn4.skygo.mn/live/disk1/TM/DASH-FTA/TM.mpd'),
    ('TV5', 'https://www.mongolsat.mn/assets/img/channel/6.png', 'https://cdn4.skygo.mn/live/disk1/TV5HD/DASH-FTA/TV5HD.mpd'),
    ('TV8 (Mongolia)', 'https://www.mongolsat.mn/assets/img/channel/18.png', 'https://cdn4.skygo.mn/live/disk1/TV8HD/DASH-FTA/TV8HD.mpd'),
    ('TV9 (Mongolia)', 'https://www.mongolsat.mn/assets/img/channel/9.png', 'https://cdn4.skygo.mn/live/disk1/TV9HD/DASH-FTA/TV9HD.mpd'),
    ('TV 25', 'https://www.mongolsat.mn/assets/img/channel/5.png', 'https://cdn4.skygo.mn/live/disk1/MN25/DASH-FTA/MN25.mpd'),
    ('UBS', 'https://i.imgur.com/dIRMYYd.png', 'https://cdn4.skygo.mn/live/disk1/UBSHD/DASH-FTA/UBSHD.mpd'),
    ('Ulzii TV', 'https://www.mongolsat.mn/assets/img/channel/28.png', 'https://cdn4.skygo.mn/live/disk1/UlziiTV/DASH-FTA/UlziiTV.mpd'),
]

MBC_HD_CHANNELS = [
    ('MBC 1', 'https://i.imgur.com/CiA3plN.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-1/15cf99af5de54063fdabfefe66adc075/index.m3u8'),
    ('MBC 4', 'https://i.imgur.com/BcXASJp.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-4/24f134f1cd63db9346439e96b86ca6ed/index.m3u8'),
    ('MBC 5', 'https://i.imgur.com/fRWaDyF.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-5/ee6b000cee0629411b666ab26cb13e9b/index.m3u8'),
    ('MBC Drama', 'https://i.imgur.com/g5PWnqp.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-drama/2c28a458e2f3253e678b07ac7d13fe71/index.m3u8'),
    ('MBC Masr', 'https://i.imgur.com/o2elx0u.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-masr/956eac069c78a35d47245db6cdbb1575/index.m3u8'),
    ('MBC Masr 2', 'https://i.imgur.com/KHo7Gtn.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-masr-2/754931856515075b0aabf0e583495c68/index.m3u8'),
    ('MBC Masr Drama', 'https://media0070.elcinema.com/tvguide/1399_1.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-masr-drama/567b703c19ede6598222de81b0e4508b/index.m3u8'),
    ('MBC Mood', 'https://shahid.mbc.net/mediaObject/c2b6a882-458b-446e-b0fe-f97f7992149a?height=auto&width=144&croppingPoint=&version=1&type=png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-mood/78367bf48ccdba501d0d014a10c21031/index.m3u8'),
    ('MBC Iraq', 'https://i.imgur.com/D0LxiPE.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-iraq/e38c44b1b43474e1c39cb5b90203691e/index.m3u8'),
    ('MBC+ Drama', 'https://i.imgur.com/lxWdjXG.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-plus-drama/e37251ec2aac8f6c98f75cd0fa37cd28/index.m3u8'),
]

CRIME_CHANNELS = [
    ('JAIL', 'https://images.sr.roku.com/idType/roku-trc/context/trc/id/645518dc5f92519688baed84d025b14e/https%3A%2F%2Fimage.roku.com%2Fbh-uploads%2Fproduction%2FinfoHUDLogo%2F1709832057729_JAIL_IMAGE_HUD_2_Meela_Hice.png', 'https://jmp2.uk/rok-645518dc5f92519688baed84d025b14e.m3u8'),
    ('60 Days in Jail', 'https://images-2.rakuten.tv/storage/global-live-channel/translation/artwork/df8c7463-dc5c-4301-9b03-0307c17a37fb.jpeg', 'https://3f73a77a.wurl.com/master/f36d25e7e52f1ba8d7e56eb859c636563214f541/UmFrdXRlblRWLWdiXzYwRGF5c0luSU5UTF9ITFM/playlist.m3u8?ads.amznbrmid=&ads.amznregion=&ads.amznslots=&ads.app_bundle=com.rakutentv.web&ads.app_store_url=rakuten.tv&ads.app_version=&ads.brand_name=&ads.content_categories=IAB1&ads.content_genre=crime&ads.content_livestream=0&ads.device_lmt=0&ads.device_make=chrome&ads.device_model=GENERIC&ads.device_type=web&ads.device_year=1970&ads.env=prod&ads.extra_eids=&ads.gam_correlator=283910008697892&ads.gdpr_consent=&ads.ifa_type=ppid&ads.inv_partner_domain=rakuten.tv&ads.ip=185.164.139.44&ads.market=uk&ads.network_name=RakutenTV&ads.nonce=&ads.os_language=&ads.placement=1&ads.player_height=1080&ads.player_width=1920&ads.pod_type=playerpage_midroll&ads.ppid=e3dd2658-e93a-4cee-9d4b-27200826a904&ads.prodq=1&ads.rating=15&ads.rtv_content_id=7169&ads.rtv_content_language=en&ads.rtvid=271858&ads.streaming_id=75a18b19-fdec-421e-a90f-b89dc7f2e12b&ads.tivo_devcountry=&ads.tivo_devmakedate=&ads.tivo_mvpd=&ads.tivo_platform=&ads.tivo_usid=&ads.tivo_uxloc=&ads.user_type=visitor&ads.wurl_channel_id=2077'),
    ('Women Behind Bars', 'https://tcl-channel-cdn.ideonow.com/static/channel/XU206578/1747685981446446655-WomenBehindBarsSC_logo_color.png', 'https://d3f4oii5n0oeqi.cloudfront.net/11701/88884592/hls/master.m3u8?ads._fw_app_bundle=%5BTCL_APP_BUNDLE%5D&ads._fw_app_store_url=%5BTCL_APP_STORE_URL%5D&ads._fw_content_category=IAB1-5&ads._fw_content_genre=television&ads._fw_content_language=en&ads._fw_content_rating=tv-14&ads._fw_coppa=0&ads._fw_deviceMake=%5BDEVICE_MAKE%5D&ads._fw_device_model=%5BDEVICE_MODEL%5D&ads._fw_devicetype=3-Connected_TV&ads._fw_h_x_country=US&ads._fw_is_lat=%5BLMT%5D&ads._fw_player_height=1080&ads._fw_player_width=1920&ads._fw_us_privacy=1YN-&ads.appName=%5BAPP_NAME%5D&ads.appVersion=%5BAPP_VERSION%5D&ads.caid=FilmRise&ads.csid=tcl2_us_womenbehindbars_ssai&ads.genre=Action%252CAdventure%252CComedy%252CCrime%252CDrama%252CFamily%252CFantasy%252CHorror%252CMystery%252CRomance%252CSci-Fi%252CThriller%252CWar%252CWestern%252CSuperhero&ads.xumo_channelId=88884592&ads.xumo_channelName=FilmRise&ads.xumo_contentId=5&ads.xumo_contentName=FilmRise&ads.xumo_ifa=%5BIFA%5D&ads.xumo_ifaType=%5BIFA_TYPE%5D&ads.xumo_providerId=5&ads.xumo_providerName=FilmRise&ads.xumo_streamId=88884592&declaredCC1Language=en&includeAssetTags=true'),
    ('Locked Up Abroad', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US4100035CD_20260421T133643SQUARE.png', 'https://jmp2.uk/stvp-US4100035CD'),
    ('COPS', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US10000092P_20260421T142126SQUARE.png', 'https://jmp2.uk/stvp-US10000092P'),
    ("World's Wildest Police Videos", 'https://tcl-channel-cdn.ideonow.com/static/channel/XU207744/4791328654122968-1732005275274270208-ChannelLogoBackground_WithLogo_FilmRiseWorldsWildestPoliceVideos_1920x1920.jpg', 'https://d3f4oii5n0oeqi.cloudfront.net/11701/88884651/hls/master.m3u8?ads._fw_app_bundle=%5BTCL_APP_BUNDLE%5D&ads._fw_app_store_url=%5BTCL_APP_STORE_URL%5D&ads._fw_content_category=IAB1-5&ads._fw_content_genre=television&ads._fw_content_language=en&ads._fw_content_rating=tv-14&ads._fw_coppa=0&ads._fw_deviceMake=%5BDEVICE_MAKE%5D&ads._fw_device_model=%5BDEVICE_MODEL%5D&ads._fw_devicetype=3-Connected_TV&ads._fw_h_x_country=%5BH_X_COUNTRY%5D&ads._fw_is_lat=%5BLMT%5D&ads._fw_player_height=1080&ads._fw_player_width=1920&ads._fw_us_privacy=1YN-&ads.appName=%5BAPP_NAME%5D&ads.appVersion=%5BAPP_VERSION%5D&ads.caid=worldswildestpolicevideos&ads.channelId=88884651&ads.channelName=AscendingMediaGroupWorldsWildestPoliceVideos&ads.csid=tcl2_us_worldswildestpolicevideos_ssai&ads.genre=television&ads.xumo_channelId=88884651&ads.xumo_channelName=AscendingMediaGroupWorldsWildestPoliceVideos&ads.xumo_contentId=4426&ads.xumo_contentName=AscendingMediaGroupWorldsWildestPoliceVideos&ads.xumo_ifa=%5BIFA%5D&ads.xumo_ifaType=%5BIFA_TYPE%5D&ads.xumo_providerId=4426&ads.xumo_providerName=AscendingMediaGroupWorldsWildestPoliceVideos&ads.xumo_streamId=88884651&declaredCC1Language=en&includeAssetTags=true'),
    ('TruBlu Crime Channel', 'https://images.sr.roku.com/idType/roku-trc/context/trc/id/aee4056540505e84a2196b4d2263b745/https%3A%2F%2Fimage.roku.com%2Fbh-uploads%2Fproduction%2FinfoHUDLogo%2F1695170771746_Image_HUD_1_Misael_Caraballo.png', 'https://jmp2.uk/rok-aee4056540505e84a2196b4d2263b745.m3u8'),
    ('A&E Alaska State Troopers', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US1900023QQ_20260727T081400SQUARE.png', 'https://jmp2.uk/stvp-US1900023QQ'),
    ('Court TV', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/USBA34000049Z_20260825T035901SQUARE.png', 'https://jmp2.uk/stvp-USBA34000049Z'),
    ('Law & Crime', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/USAK3508710A_20260915T034953SQUARE.png', 'https://jmp2.uk/stvp-USAK3508710A'),
    ('Real Crime', 'https://images.sr.roku.com/idType/roku-trc/context/trc/id/cc72c25b76295e07862192d21bbff05b/https%3A%2F%2Fimage.roku.com%2Fbh-uploads%2Fproduction%2FinfoHUDLogo%2F1669079132437_RealCrime_White_260x147_Horizontal.png', 'https://jmp2.uk/rok-cc72c25b76295e07862192d21bbff05b.m3u8'),
    ('Forensic Files', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/USBB3200017MY_20260922T055601SQUARE.png', 'https://jmp2.uk/stvp-USBB3200017MY'),
    ('Unsolved Mysteries', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/USBB3200018Q6_20250211T021703SQUARE.png', 'https://jmp2.uk/stvp-USBB3200018Q6'),
    ('Dog the Bounty Hunter', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US900002IH_20260901T055805SQUARE.png', 'https://jmp2.uk/stvp-US900002IH'),
    ('A&E Crime 360', 'http://img.platform.wurl.dev/channel/393/lg/9045f5/LG-400x225_v3.png', 'https://aenetworks.global.transmit.live/hls/68b76f7c793640e982cd670c/v1/aenetworks_crime360_1/lg_us/latest/main/hls/playlist.m3u8'),
    ('The New Detectives', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/USAJ3504547A_20260421T133611SQUARE.png', 'https://jmp2.uk/stvp-USAJ3504547A'),
    ('Crime & Justice', 'https://images-1.rakuten.tv/storage/global-live-channel/translation/artwork/d3f49153-3920-4171-8792-249e96302f95.jpeg', 'https://32e34bca.wurl.com/master/f36d25e7e52f1ba8d7e56eb859c636563214f541/UmFrdXRlblRWLWdiX0NyaW1lSnVzdGljZVVLX0hMUw/playlist.m3u8?ads.amznbrmid=&ads.amznregion=&ads.amznslots=&ads.app_bundle=com.rakutentv.web&ads.app_store_url=rakuten.tv&ads.app_version=&ads.brand_name=&ads.content_categories=IAB1&ads.content_genre=crime%2Claw&ads.content_livestream=0&ads.device_lmt=0&ads.device_make=chrome&ads.device_model=GENERIC&ads.device_type=web&ads.device_year=1970&ads.env=prod&ads.extra_eids=&ads.gam_correlator=283910008697892&ads.gdpr_consent=&ads.ifa_type=ppid&ads.inv_partner_domain=rakuten.tv&ads.ip=185.164.139.44&ads.market=uk&ads.network_name=RakutenTV&ads.nonce=&ads.os_language=&ads.placement=1&ads.player_height=1080&ads.player_width=1920&ads.pod_type=playerpage_midroll&ads.ppid=e3dd2658-e93a-4cee-9d4b-27200826a904&ads.prodq=1&ads.rating=7&ads.rtv_content_id=7154&ads.rtv_content_language=en&ads.rtvid=271858&ads.streaming_id=15be2252-8042-4f52-bae5-cf4616bb8a92&ads.tivo_devcountry=&ads.tivo_devmakedate=&ads.tivo_mvpd=&ads.tivo_platform=&ads.tivo_usid=&ads.tivo_uxloc=&ads.user_type=visitor&ads.wurl_channel_id=2108'),
]


def _ukch(name, logo, stream):
    return ('#EXTINF:-1 tvg-id="%s" group-title="\U0001f1ec\U0001f1e7 انگلیس" tvg-logo="%s",%s' % (UK_EPG_ID.get(name, ""), logo, name), stream)

def _dech(name, path, epg_id, logo):
    return ('#EXTINF:-1 tvg-id="%s" group-title="\U0001f1e9\U0001f1ea آلمان" tvg-logo="%s",%s' % (epg_id, logo, name),
            "http://85.237.89.70:9590/de-s/%s/index.m3u8" % path)

# 2026-12-24 owner («EPG اگه دارن فعال کن»): ids of epgshare01 UK1 / DE1, checked by hand against the real files.
# ITVBe / MTV Music / MTV Hits / Sky Cinema Action / Sony Movies / Disney Junior are not in those guides -- left without.
UK_EPG = ["https://epgshare01.online/epgshare01/epg_ripper_UK1.xml.gz", "https://epgshare01.online/epgshare01/epg_ripper_DE1.xml.gz",
          # 2026-12-26 owner («EPG اگه دارن فعال کن»): guides holding the 12-25 DRM additions
          "https://epgshare01.online/epgshare01/epg_ripper_ID1.xml.gz",
          "https://epgshare01.online/epgshare01/epg_ripper_PLEX1.xml.gz",
          "https://epgshare01.online/epgshare01/epg_ripper_US2.xml.gz",
          "https://epgshare01.online/epgshare01/epg_ripper_BE2.xml.gz"]
UK_EPG_ID = {'ITV1': 'ITV1.HD.uk', 'ITV2': 'ITV2.HD.uk', 'ITV3': 'ITV3.HD.uk', 'ITV4': 'ITV4.HD.uk', 'BBC One': 'BBC.One.Lon.HD.uk', 'BBC Two': 'BBC.Two.HD.uk', 'BBC News': 'BBC.NEWS.HD.uk', 'Channel 4': 'Channel.4.HD.uk', 'Channel 5': 'Channel.5.HD.uk', 'E4': 'E4.HD.uk', 'Film4': 'Film4.HD.uk', 'More4': 'More4.HD.uk', '4seven': '4seven.uk', 'Gold': 'U.and.GOLD.HD.uk', 'Dave': 'U.and.Dave.HD.uk', 'Alibi': 'U.and.alibi.HD.uk', 'Eden': 'U.and.Eden.uk', 'CNN International': 'CNN.HD.uk', 'Euronews': 'Euronews.uk', 'Discovery Channel': 'Discovery.HD.uk', 'Discovery Science': 'Disc.Science.uk', 'Animal Planet': 'Animal.Planet.uk', 'TLC': 'TLC.HD.uk', 'DMAX': 'DMAX.uk', 'Food Network': 'Food.Network.uk', 'Comedy Central': 'ComedyCentral.uk', 'Cartoon Network': 'Cartoon.Net.HD.uk', 'Boomerang': 'Boomerang.HD.uk', 'Cartoonito': 'Cartoonito.uk', 'Nickelodeon': 'NickelodeonHD.uk', 'Nicktoons': 'Nicktoons.uk', 'Sky Kids': 'Sky.Kids.HD.uk', 'Cineedge (2)': 'CINEEDGE.id', 'MotoGP Channel': 'plex.tv.MotoGP.Channel.plex', 'NEW KFOOD': 'plex.tv.NEW.KFOOD.plex', 'TENNIS 2 FHD': 'plex.tv.Tennis.Channel.2.plex', 'Action MAX HD East': 'ActionMAX.HD.us2', 'Cinemax HD East': 'Cinemax.HD.us2', 'Gravitas Movies': 'plex.tv.Gravitas.Movies.plex', 'HBO Latino': 'HBO.Latino.HD.us2', 'HBO Zone': 'HBO.Zone.HD.us2', 'Hallmark Movies & More': 'plex.tv.Hallmark.Movies.&.More.plex', 'Lifetime Movies Love & Drama': 'plex.tv.Lifetime.Movies.Love.&.Drama.plex', 'OUTflix Movies': 'plex.tv.OUTFLIX.MOVIES.plex', 'Universal Movies': 'Universal.Movies.us2', 'Great! Mystery': 'Great!.Mystery.be'}

# 2026-12-24 owner («تمام شبکه‌ها در یه فولدر به نام انگلیس»): every UK channel of the 85.237.89.70 restream
# (no DRM, each one tested with a real segment). Unofficial host: _alive drops whatever stops answering on each build
# and it comes back by itself once it answers again. The host also has a de-s/ folder (German) -- not taken.
UK_CHANNELS = [
    _ukch("ITV1", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/itv-1-uk.png", "http://85.237.89.70:9590/uk-s/ITV-1/index.m3u8"),
    _ukch("ITV2", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/itv-2-uk.png", "http://85.237.89.70:9590/uk-s/ITV-2/index.m3u8"),
    _ukch("ITV3", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/itv-3-uk.png", "http://85.237.89.70:9590/uk-s/ITV-3/index.m3u8"),
    _ukch("ITV4", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/itv-4-uk.png", "http://85.237.89.70:9590/uk-s/ITV-4/index.m3u8"),
    _ukch("ITVBe", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/itv-be-uk.png", "http://85.237.89.70:9590/uk-s/ITV-Be/index.m3u8"),
    _ukch("BBC One", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/bbc-one-uk.png", "http://85.237.89.70:9590/uk-s/BBC-One-HD/index.m3u8"),
    _ukch("BBC Two", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/bbc-two-uk.png", "http://85.237.89.70:9590/uk-s/BBC-Two-HD/index.m3u8"),
    _ukch("BBC News", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/bbc-news-uk.png", "http://85.237.89.70:9590/uk-s/BBC-News/index.m3u8"),
    _ukch("Channel 4", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/channel-4-uk.png", "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(c4)/manifest.mpd"),
    _ukch("Channel 5", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/channel-5-uk.png", "http://85.237.89.70:9590/uk-s/Channel-5/index.m3u8"),
    _ukch("E4", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/e-4-uk.png", "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(e4)/manifest.mpd"),
    _ukch("Film4", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/film-4-uk.png", "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(f4)/manifest.mpd"),
    _ukch("More4", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/4-more-uk.png", "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(m4)/manifest.mpd"),
    _ukch("4seven", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/4-seven-uk.png", "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(4s)/manifest.mpd"),
    _ukch("Gold", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/gold-uk.png", "http://85.237.89.70:9590/uk-s/Gold/index.m3u8"),
    _ukch("Dave", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/dave-uk.png", "http://85.237.89.70:9590/uk-s/Dave-HD/index.m3u8"),
    _ukch("Alibi", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/alibi-uk.png", "http://85.237.89.70:9590/uk-s/Alibi-HD/index.m3u8"),
    _ukch("Eden", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/eden-uk.png", "http://85.237.89.70:9590/uk-s/Eden-HD/index.m3u8"),
    _ukch("CNN International", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/international/cnn-international-int.png", "http://85.237.89.70:9590/uk-s/CNN/index.m3u8"),
    _ukch("Euronews", "", "http://85.237.89.70:9590/uk-s/Euronews/index.m3u8"),
    _ukch("Sky Cinema Action", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/sky-cinema-action-uk.png", "http://85.237.89.70:9590/uk-s/Sky-Cinema-Action/index.m3u8"),
    _ukch("Sony Movies", "", "http://85.237.89.70:9590/uk-s/Sony-Movies/index.m3u8"),
    _ukch("Discovery Channel", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/discovery-channel-uk.png", "http://85.237.89.70:9590/uk-s/Discovery-Channel/index.m3u8"),
    _ukch("Discovery Science", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/discovery-science-uk.png", "http://85.237.89.70:9590/uk-s/Discovery-Science/index.m3u8"),
    _ukch("Animal Planet", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/animal-planet-uk.png", "http://85.237.89.70:9590/uk-s/Animal-Planet-HD/index.m3u8"),
    _ukch("TLC", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/tlc-uk.png", "http://85.237.89.70:9590/uk-s/TLC/index.m3u8"),
    _ukch("DMAX", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/dmax-uk.png", "http://85.237.89.70:9590/uk-s/Dmax/index.m3u8"),
    _ukch("Food Network", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/food-network-uk.png", "http://85.237.89.70:9590/uk-s/Food-Network/index.m3u8"),
    _ukch("Comedy Central", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/comedy-central-uk.png", "http://85.237.89.70:9590/uk-s/Comedy-Central-HD/index.m3u8"),
    _ukch("MTV Music", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/mtv-music-uk.png", "http://85.237.89.70:9590/uk-s/MTV-Music/index.m3u8"),
    _ukch("MTV Hits", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/mtv-hits-uk.png", "http://85.237.89.70:9590/uk-s/MTV-Hits/index.m3u8"),
    _ukch("Cartoon Network", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/cartoon-network-uk.png", "http://85.237.89.70:9590/uk-s/Cartoon-Network/index.m3u8"),
    _ukch("Boomerang", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/boomerang-uk.png", "http://85.237.89.70:9590/uk-s/Boomerang/index.m3u8"),
    _ukch("Cartoonito", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/cartoonito-uk.png", "http://85.237.89.70:9590/uk-s/Cartoonito-HD/index.m3u8"),
    _ukch("Nickelodeon", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/nickelodeon-uk.png", "http://85.237.89.70:9590/uk-s/Nickelodeon/index.m3u8"),
    _ukch("Nicktoons", "", "http://85.237.89.70:9590/uk-s/Nicktoons/index.m3u8"),
    _ukch("Sky Kids", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/united-kingdom/sky-kids-uk.png", "http://85.237.89.70:9590/uk-s/Sky-Kids-HD/index.m3u8"),
    _ukch("Cineedge (2)", "https://www.mncvision.id/userfiles/image/channel/channel_8.png", "https://otte.live.fly.ww.aiv-cdn.net/pdx-nitro/live/clients/dash/enc/jkep4tcfuk/out/v1/13282695f8bb45ae9912e9321bba21b8/cenc.mpd"),
    _ukch("MotoGP Channel", "https://cdn.motorsport.com/images/mgl/YN1RZ4b2/s1000/motogp-logo.jpg", "https://otte.live.fly.ww.aiv-cdn.net/pdx-nitro/live/clients/dash/enc/wjeweupwyc/out/v1/8197c8e055c94a868623653ac55c10bf/cenc.mpd"),
    _ukch("TENNIS 2 FHD", "https://image-resizer-cloud-cdn.api.cms.amdvids.com/image/7382296F-97F6-4450-B77B-8FE331FC04F6/3-1x1.png", "https://otte.cache.aiv-cdn.net/iad-nitro/live/clients/dash/enc/bfigtl960n/out/v1/5ba5484550e84681bff2e8ca994266c1/cenc.mpd"),
    _ukch("TSN SPORTS 2", "https://raw.githubusercontent.com/jrpahe-del/Logo/refs/heads/main/tsn.png", "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/cjglydxghe/out/v1/8977baf175da4b94873194613dd3fe55/cenc.mpd"),
    _ukch("TSN SPORTS 3", "https://raw.githubusercontent.com/jrpahe-del/Logo/refs/heads/main/tsn.png", "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/lsibpqruq1/out/v1/748887d614a84913ba8bcdf3c82823e6/cenc.mpd"),
    _ukch("TSN SPORTS 4", "https://raw.githubusercontent.com/jrpahe-del/Logo/refs/heads/main/tsn.png", "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/ihys8nw4wv/out/v1/fde190f369484bc6b6117cc16cd82a9f/cenc.mpd"),
    _ukch("Home Crasher", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/misc/placeholder.png", "https://a82aivottlinear-a.akamaihd.net/OTTB/PDX/clients/dash-sd/enc/djm9xxvfud/out/v1/745da049932d4db4b5148638ed3c08f0/cenc-sd.mpd"),
    _ukch("NEW KFOOD", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/misc/placeholder.png", "https://a76aivottlinear-a.akamaihd.net/OTTB/pdx-nitro/live/clients/dash/enc/wrc2mmbfhf/out/v1/6b5f96b0ac5c4e6f9306f9606432ae87/cenc.mpd"),
    _ukch("TUDN Cambiale 5", "https://raw.githubusercontent.com/movietrailersxxi-pixel/newalpha/main/dt/uploads/gambar_e3debe503f70ce93dfd9faf560fb618c23db68a1.png", "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/ntkdl68eob/out/v1/bd5dfb7676994383881bc6e71877d29d/cenc.mpd"),
    _ukch("TUDN Deportes", "https://raw.githubusercontent.com/movietrailersxxi-pixel/newalpha/main/dt/uploads/gambar_10dcc29532101cc5dc0fc49dc1433431a5f932b6.png", "https://otte.cache.aiv-cdn.net/gru-nitro/live/clients/dash/enc/o2vy4aahsh/out/v1/e293c932745a44dcaf897573dfc53532/cenc.mpd"),
    # 2026-12-26 owner («همه را اضافه کن»): movie channels that carry a subtitle track and
    # were not already in arabdrm / this playlist. Subtitle language in the comment.
    _ukch('Action MAX HD East', 'https://raw.githubusercontent.com/jrpahe-del/Logo/refs/heads/main/starmax.png', 'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/995zvakyej/out/v1/3fa049c0afea4a83bb5f508f1859f160/cenc.mpd'),  # subs: eng
    _ukch('Cinemax HD East', 'https://raw.githubusercontent.com/jrpahe-del/Logo/refs/heads/main/hbocinemax.png', 'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/rckhgp0mdp/out/v1/3952b81ea31d45b38372b128371301d2/cenc.mpd'),  # subs: eng
    _ukch('Cinemax Latino', 'https://raw.githubusercontent.com/jrpahe-del/Logo/refs/heads/main/hbocinemax.png', 'https://a61aivottlinear-a.akamaihd.net/OTTB/pdx-nitro/live/clients/dash/enc/bkuvpo3icw/out/v1/04fe99d2ed564ee18f3d504528ef131c/cenc.mpd'),  # subs: spa
    _ukch('Cinemax West', 'https://m.media-amazon.com/images/G/01/digital/video/Linear_Clean_Slate/CINEMAX_WEST_WHITE_1920x1080_f._SL170_FMpng_.png', 'https://a181aivottlinear-a.akamaihd.net/OTTB/iad-nitro/live/clients/dash/enc/zewdvsfpre/out/v1/d65e537877cc4112b8fd88c6210f39da/cenc.mpd'),  # subs: eng
    _ukch('Drama Hotpot', 'https://raw.githubusercontent.com/endahe/logo/refs/heads/main/dhospot.png', 'https://b27a6dd8a86c3e4ba93fbae22aaaac64.pmqrop.channel-assembly.mediatailor.ap-southeast-1.amazonaws.com/v1/channel/FAST_4/dash.mpd'),  # subs: eng,msa,zho
    _ukch('GREAT! movies', 'https://d2n0069hmnqmmx.cloudfront.net/epgdata/1.0/newchanlogos/512/512/skychb3709.png', 'https://amg01753-narrativeuk-amg01753c3-lg-gb-1833.playouts.now.amagi.tv/playlist/amg01753-narrativeuk-greatmovies-lggb/playlist.m3u8'),  # subs: eng
    _ukch('Gravitas Movies', 'https://i.imgur.com/H2hD4vT.png', 'https://d6dg3ebeih71x.cloudfront.net/Gravitas_Movies.m3u8'),  # subs: eng
    _ukch('HBO 2', '', 'http://185.227.34.179:8080/hbo-2-hd/index.m3u8'),  # subs: pol
    _ukch('HBO Latino', 'https://www.multivu.com/players/English/7307451-hbo-latino-programacion-original-de-alta-calidad-totalmente-nueva-otono-2014/gallery//image/fd052c4c-d1e1-4ac4-bf6d-7c1d4c29f3ac.png', 'https://a201aivottlinear-a.akamaihd.net/OTTB/iad-nitro/live/clients/dash/enc/pybcooahnm/out/v1/d5a5fd1cd9074da3b20ebdf8ebfaecb6/cenc.mpd'),  # subs: spa
    _ukch('HBO Zone', 'https://www.tvinsider.com/wp-content/uploads/2022/03/hbo-zone.png', 'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/u7xfabrc5b/out/v1/67371e988d6649afbde43ba1e9747550/cenc.mpd'),  # subs: eng
    _ukch('Hallmark Movies & More', 'https://provider-static.plex.tv/epg/cms/production/29af70d1-d3ba-4a16-bc4d-bd99e7e7def4/hallmark-movies-and-more_color.png', 'https://pb-clwlfvkqpn19r.akamaized.net/Hallmark_Movies_&_More.m3u8'),  # subs: eng
    _ukch('Lifetime Movies', 'https://i.imgur.com/BWmqYTO.png', 'https://amg00276-amg00276c21-samsung-gb-5270.playouts.now.amagi.tv/playlist.m3u8'),  # subs: en
    _ukch('Lifetime Movies Love & Drama', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US1600002OK_20260727T081354SQUARE.png', 'https://d1s7megtamek6r.cloudfront.net/Lifetime_Love_and_Drama.m3u8'),  # subs: en
    _ukch('More MAX HD East', 'https://raw.githubusercontent.com/jrpahe-del/Logo/refs/heads/main/starmax.png', 'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/bw5g1vx3k9/out/v1/6913f190498b44c8a705e91728401769/cenc.mpd'),  # subs: eng
    _ukch('MovieSphere AU', 'https://i.imgur.com/0sfk3yp.png', 'https://amg00353-lionsgatefilmsi-moviesphereaus-samsungau-7qzhf.amagi.tv/playlist/amg00353-lionsgatefilmsi-moviesphereaus-samsungau/playlist.m3u8'),  # subs: eng
    _ukch('MovieSphere UK', 'https://i.imgur.com/0sfk3yp.png', 'https://moviesphereuk-samsunguk.amagi.tv/playlist.m3u8'),  # subs: eng
    _ukch('OUTflix Movies', 'https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US8000024G_20260915T035051SQUARE.png', 'https://dg37ei3o66x3s.cloudfront.net/OutTV_US.m3u8'),  # subs: eng
    _ukch('Universal Movies', 'https://static.wikia.nocookie.net/20th-century-studios-fanmade/images/a/ae/135-1358497_universal-logo-universal-pictures-logo-png.png/revision/latest/scale-to-width-down/1457?cb=20220109042451', 'https://d4whmvwm0rdvi.cloudfront.net/10007/99991621/hls/master.m3u8?ads.xumo_channelId=99991621&ads.asnw=169843&ads.afid=158702674&ads.sfid=16926435&ads.csid=xumo__rottentomatoesrttv_ssai_cro&ads._fw_is_lat=&ads._fw_us_privacy=&ads._fw_coppa=0&ads._fw_did=&ads._fw_vcid2=512116:&ads._fw_app_bundle=&ads._fw_app_store_url=&ads._fw_content_category=&ads._fw_content_genre=&ads._fw_content_language=&ads._fw_content_rating=&ads._fw_deviceMake=&ads._fw_device_model=&ads._fw_deviceType=3-Connected_TV&ads.appVersion=&ads.appName=XumoPlay&ads.xumo_contentId=2659&ads.xumo_contentName=RottenTomatoesRTTV&ads.xumo_providerId=2659&ads.xumo_providerName=RottenTomatoesRTTV&ads.channelId=99991621&ads._fw_ifa_type='),  # subs: CC
    _ukch('Great! Mystery', 'https://d3bd0tgyk368z1.cloudfront.net/feeds/images/narrative/GREAT!_mystery_400x200.png', 'https://amg01753-amg01753c8-rakuten-gb-8150.playouts.now.amagi.tv/playlist/amg01753-narrativeuk-greatmystery-rakutengb/playlist.m3u8'),  # subs: eng
]

# 2026-12-24 owner («نسخهٔ زیرنویس‌دار پایدار»): Channel 4 family straight from Channel 4's own CDN -- 1080p,
# English WebVTT subtitle track, CENC with a static ClearKey (same keys on GitHub since 2025-06; KIDs checked
# against each init segment's tenc box). Opens from MX/US, not geo-blocked.
UK_DRM = {
    "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(c4)/manifest.mpd": "0000000000000000000000000063340a:5ce85f1aa5771900b952f0ba58857d7a",
    "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(e4)/manifest.mpd": "0000000000000000000000000065340a:88a5d26b2dc54896693dea815df7c592",
    "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(f4)/manifest.mpd": "0000000000000000000000000066340a:627bcdc9e9556a74b05c5d311d8d2a61",
    "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(m4)/manifest.mpd": "000000000000000000000000006d340a:efee11d60dd6a2afb6865fc141e1c4a0",
    "https://olsp.live.dash.c4assets.com/dash_iso_sp_tl/live/channel(4s)/manifest.mpd": "0000000000000000000000000034730a:19bfb83e0e0f40f6eef4eccedbfa7bb8",
    "https://otte.live.fly.ww.aiv-cdn.net/pdx-nitro/live/clients/dash/enc/jkep4tcfuk/out/v1/13282695f8bb45ae9912e9321bba21b8/cenc.mpd": "5e08a6933238d3fb585c00a7d95e896c:2d55d1208eaeabcc57e3b7b92c4e9f09",
    "https://otte.live.fly.ww.aiv-cdn.net/pdx-nitro/live/clients/dash/enc/wjeweupwyc/out/v1/8197c8e055c94a868623653ac55c10bf/cenc.mpd": "e03f302ec4dabcccca82cc9f76731ec9:53ea1027d2bf2893a552cf15bc0366de",
    "https://otte.cache.aiv-cdn.net/iad-nitro/live/clients/dash/enc/bfigtl960n/out/v1/5ba5484550e84681bff2e8ca994266c1/cenc.mpd": "59f50679c9e60963bd0cb6640992aaaa:8685817c4d31f322e08940feeae2855a",
    "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/cjglydxghe/out/v1/8977baf175da4b94873194613dd3fe55/cenc.mpd": "85b277daf5aae05833fe43a68f587968:d52d7e9bc0bcd98787efd547ac91eca0",
    "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/lsibpqruq1/out/v1/748887d614a84913ba8bcdf3c82823e6/cenc.mpd": "d3250252765347a0c2603c6cb4869f8c:0c19319460da7e9ed816db46ce839b37",
    "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/ihys8nw4wv/out/v1/fde190f369484bc6b6117cc16cd82a9f/cenc.mpd": "abc5b2883121012850ebda05b528c5ec:e5250924f4b738905f7163a0134587a7",
    "https://a82aivottlinear-a.akamaihd.net/OTTB/PDX/clients/dash-sd/enc/djm9xxvfud/out/v1/745da049932d4db4b5148638ed3c08f0/cenc-sd.mpd": "53ff5adf42d6c9bc1043248f17782efe:76252c668a94753e9a5a58c8e17880e3",
    "https://a76aivottlinear-a.akamaihd.net/OTTB/pdx-nitro/live/clients/dash/enc/wrc2mmbfhf/out/v1/6b5f96b0ac5c4e6f9306f9606432ae87/cenc.mpd": "367f9bf4d0684f109d74a9eeb68d32be:59983c58c1b0daa1dcc370f697ccaead",
    "https://otte.cache.aiv-cdn.net/bom-nitro/live/clients/dash/enc/ntkdl68eob/out/v1/bd5dfb7676994383881bc6e71877d29d/cenc.mpd": "d695093ea3e66d75a4d213a3e2cbf360:01be3f645e89a067d2786c295f68dde4",
    "https://otte.cache.aiv-cdn.net/gru-nitro/live/clients/dash/enc/o2vy4aahsh/out/v1/e293c932745a44dcaf897573dfc53532/cenc.mpd": "763ce1ebcaf23502c8cf357c6ef423e1:0c5e6c0820a1ea28753721db00272411",
    'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/995zvakyej/out/v1/3fa049c0afea4a83bb5f508f1859f160/cenc.mpd': '046c374a3db594dfb32cba86d2e4f72f:04c00a6ed0fc4ce37841210a42eeeb35',
    'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/rckhgp0mdp/out/v1/3952b81ea31d45b38372b128371301d2/cenc.mpd': 'e9d47d7a5b1875534d1acb2d154d3a30:5ffb5cb49e64eba2309d18b781a8825d',
    'https://a61aivottlinear-a.akamaihd.net/OTTB/pdx-nitro/live/clients/dash/enc/bkuvpo3icw/out/v1/04fe99d2ed564ee18f3d504528ef131c/cenc.mpd': '3e429eb91a1791d55df2a554dc58dda7:2f688f94ef580a61eada6932598137e4',
    'https://a181aivottlinear-a.akamaihd.net/OTTB/iad-nitro/live/clients/dash/enc/zewdvsfpre/out/v1/d65e537877cc4112b8fd88c6210f39da/cenc.mpd': 'bf813dc4a32e0e9bcbce4446a65f4b12:eb9973b1a30c76812aa7ca8864b6a3c1',
    'https://a201aivottlinear-a.akamaihd.net/OTTB/iad-nitro/live/clients/dash/enc/pybcooahnm/out/v1/d5a5fd1cd9074da3b20ebdf8ebfaecb6/cenc.mpd': '0b380bec87af5c16ee145bbf8cd7d65e:edcb65d1269bd76f166d6bc56114211f',
    'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/u7xfabrc5b/out/v1/67371e988d6649afbde43ba1e9747550/cenc.mpd': '81a74ef0cf71e28d5d9bc55d5fd7921a:884e89f90a9f5cbaaa5c2a451e1d8f86',
    'https://otte.live.fly.ww.aiv-cdn.net/iad-nitro/live/clients/dash/enc/bw5g1vx3k9/out/v1/6913f190498b44c8a705e91728401769/cenc.mpd': '81a74ef0cf71e28d5d9bc55d5fd7921a:884e89f90a9f5cbaaa5c2a451e1d8f86',
}

def _uk_props(stream):
    if stream not in UK_DRM:
        return _AF_NORMAL
    return "\n".join(["#KODIPROP:inputstream.adaptive.manifest_type=mpd",
                      "#KODIPROP:inputstream.adaptive.license_type=clearkey",
                      "#KODIPROP:inputstream.adaptive.license_key=" + UK_DRM[stream]])

# 2026-12-24 owner: the same host's German folder (de-s/), every channel tested with a real segment.
DE_CHANNELS = [
    _dech("ZDF", "ZDF", "ZDF.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/zdf-de.png"),
    _dech("ZDFinfo", "ZDF-Info", "ZDFinfo.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/zdf-info-de.png"),
    _dech("RTL", "RTL", "RTL.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/rtl-de.png"),
    _dech("RTL Zwei", "RTL-Zwei", "RTLZWEI.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/rtl-zwei-de.png"),
    _dech("Nitro", "RTL-Nitro", "NITRO.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/nitro-de.png"),
    _dech("VOX", "VOX-HD", "VOX.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/vox-de.png"),
    _dech("ProSieben", "Pro7-HD", "ProSieben.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/pro-sieben-de.png"),
    _dech("ProSieben Maxx", "Pro7-Maxx", "ProSieben.MAXX.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/pro-sieben-maxx-de.png"),
    _dech("DMAX", "Dmax-HD", "DMAX.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/dmax-de.png"),
    _dech("History", "History-HD", "The.HISTORY.Channel.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/history-de.png"),
    _dech("13th Street", "13th-Street-HD", "13th.Street.Universal.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/13th-street-de.png"),
    _dech("National Geographic", "Nat-Geo-HD", "Nat.Geo.HD.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/national-geographic-de.png"),
    _dech("Nat Geo Wild", "Nat-Geo-Wild", "NAT.GEO.WILD.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/nat-geo-wild-de.png"),
    _dech("Animal Planet", "Animal-Planet", "Animal.Planet.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/animal-planet-de.png"),
    _dech("MTV", "MTV-HD", "MTV.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/mtv-de.png"),
    _dech("Deluxe Music", "Deluxe-Music-HD", "DELUXE.MUSIC.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/deluxe-music-de.png"),
    _dech("Nickelodeon", "Nickelodeon", "nick.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/nickelodeon-de.png"),
    _dech("Nick Jr.", "Nick-Jr", "Nick.Jr..de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/nick-jr-de.png"),
    _dech("Cartoon Network", "Cartoon-Network", "Cartoon.Network.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/cartoon-network-de.png"),
    _dech("Cartoonito", "Cartoonito", "Cartoonito.de", ""),
    _dech("Disney Channel", "Disney-Channel", "Disney.Channel.de", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/disney-channel-de.png"),
    _dech("Disney Junior", "Disney-Junior", "", ""),
]

NEWS_CHANNELS = [
    # ─── فارسی/ایرانی ───────────────────────────────────────────────────────
    # ponytail: tv-logo/tv-logos dropped its iran/ and qatar/ country folders in a repo
    # reorg (2026-07) -- these paths 404 now. Iran International has no replacement in
    # that repo; using iptv-org's own logos.json entry instead.
    _ch("Iran International",    "https://i.imgur.com/55RpaF3.png",              "https://hlspackager.akamaized.net/live/DB/IRAN_INTERNATIONAL/HLS/IRAN_INTERNATIONAL.m3u8"),
    _ch("Iran International (Backup)", "https://i.imgur.com/55RpaF3.png",        "https://dev-live.livetvstream.co.uk/LS-63503-4/index.m3u8"),
    _ch("BBC Persian",           "https://upload.wikimedia.org/wikipedia/en/4/44/BBC_News_Persian_Logo.jpg", "https://vs-hls-pushb-ww-live.akamaized.net/x=4/i=urn:bbc:pips:service:bbc_persian_tv/t=3840/v=pv14/b=5070016/main.m3u8"),
    _ch("BBC Persian (Backup)",  "https://upload.wikimedia.org/wikipedia/en/4/44/BBC_News_Persian_Logo.jpg", "https://vs-hls-pushb-ww-live.akamaized.net/x=4/i=urn:bbc:pips:service:bbc_persian_tv/mobile_wifi_main_hd_abr_v2.m3u8"),
    _ch("VOA Persian",           "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/voapersian.default.png", "https://voa-ingest.akamaized.net/hls/live/2033876/tvmc07/playlist.m3u8"),
    _ch("VOA Persian (Backup)",  "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/voapersian.default.png", "https://voaphls.wns.live/hls/stream.m3u8"),
    _ch("Press TV",              _L+"/international/press-tv-int.png",           "https://live.presstv.ir/hls/presstv_5_482/index.m3u8"),
    _ch("DEJ TV",                "https://www.parsatv.com/index_files/channels/dejtv.jpg", "https://rdejhls.wns.live/hls/stream.m3u8"),
    _ch("MelliG TV",             "https://www.parsatv.com/index_files/channels/melligtv.jpg", "https://mellihls.wns.live/hls/stream.m3u8"),
    _ch("Radio Farda TV",        "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/radiofarda.default.svg", "https://rferl-ingest.akamaized.net/hls/live/2121768/tvmc01/playlist.m3u8"),
    _ch("Khabarbin TV",          "https://www.parsatv.com/index_files/channels/khabarbin.png", "https://khbhls.wns.live/hls/stream.m3u8"),
    _ch("Tapesh",                "https://raw.githubusercontent.com/picons/picons/master/build-source/logos/pbctapesh.default.png", "https://maxtvhls.wns.live/hls/stream.m3u8"),
    # سیمای آزادی: dynamic, see load_simay_live() — refreshed every 4h so a rotated CDN URL doesn't go dead
    # ─── عربی ───────────────────────────────────────────────────────────────
    _ch("Al Jazeera English",    _L+"/united-kingdom/aljazeera-uk.png",          "https://live-hls-apps-aje-fa.getaj.net/AJE/index.m3u8"),
    # 2026-09-24 owner: famous English news channels missing (iptv-org, tested)
    _ch("ABC News Australia", "https://i.imgur.com/BrW7gk8.png", "https://abc-news-dmd-streams-1.akamaized.net/out/v1/701126012d044971b3fa89406a440133/index.m3u8"),
    _ch("NBC News NOW", "https://i.imgur.com/JZt2qh5.png", "https://d1bl6tskrpq9ze.cloudfront.net/hls/master.m3u8?ads.xumo_channelId=99984003"),
    _ch("TRT World", "https://upload.wikimedia.org/wikipedia/commons/thumb/2/27/TRT_World.svg/960px-TRT_World.svg.png", "https://tv-trtworld.medya.trt.com.tr/master.m3u8"),
    _ch("i24NEWS English", "https://upload.wikimedia.org/wikipedia/commons/thumb/7/79/LOGO_i24NEWS.png/960px-LOGO_i24NEWS.png", "https://i24newsenglish-cdn.encoders.immergo.tv/master.m3u8"),
    _ch("Newsmax", "https://upload.wikimedia.org/wikipedia/commons/thumb/8/85/Newsmax_logo.svg/960px-Newsmax_logo.svg.png", "https://nmx1ota.akamaized.net/hls/live/2107010/Live_1/index.m3u8"),
    # 2026-10-01 owner: OAN Plus (all 3 working sources, tested) permanently in the news group
    _ch("OAN Plus (Xumo)", "https://image.xumo.com/v1/channels/channel/99951404/168x168.png?type=color_onBlack", "https://dbrb49pjoymg4.cloudfront.net/10001/99951404/hls/playlist.m3u8?includeAssetTags=true&ads.xumo_channelId=99951404&ads.xumo_streamId=99951404"),
    _ch("OAN Plus (TCL)", "https://image.xumo.com/v1/channels/channel/99951404/168x168.png?type=color_onBlack", "https://amgx0019-amagicontentplu-oneamericanews-tcl-ideo-toha9.amagi.tv/playlist/amgx0019-amagicontentplu-oneamericanews-tcl-ideo/playlist.m3u8"),
    _ch("One America News (OAN)", "https://schedulesdirect-api20141201-logos.s3.dualstack.us-east-1.amazonaws.com/stationLogos/s83953_dark_360w_270h.png", "https://a-cdn.klowdtv.com/live1/oan_720p/chunks.m3u8"),
    # 2026-10-01 owner: more news channels of the same family as OAN (US conservative news/opinion), all tested live
    _ch("Real America's Voice", "https://schedulesdirect-api20141201-logos.s3.dualstack.us-east-1.amazonaws.com/stationLogos/s116186_dark_360w_270h.png", "https://2-fss-2.streamhoster.com/pl_118/206858-4404454-1/playlist.m3u8"),
    _ch("Real America's Voice (LG)", "https://schedulesdirect-api20141201-logos.s3.dualstack.us-east-1.amazonaws.com/stationLogos/s116186_dark_360w_270h.png", "https://wurlperformanceonemedia.global.transmit.live/hls/69d93e1344d5f8fbce12e874/v1/p1media_americasvoice_1/lg_us/latest/main/hls/AVWurlTRCABR.m3u8"),
    _ch("Salem News Channel", "https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US3700004Y0_20260421T133623SQUARE.png", "https://jmp2.uk/stvp-US3700004Y0"),
    _ch("The Daily Wire TV", "https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US1700030R0_20260915T035257SQUARE.png", "https://jmp2.uk/stvp-US1700030R0"),
    _ch("Newsmax 2", "https://d3bd0tgyk368z1.cloudfront.net/resized_images/NWSMX/resized_419198510ebc161698dfa13f3349a70d2b8ee490d24358cc3cdc763e86aebcb2_censoredlosingourfirstfreedomsjpg_400_225.png", "https://amg00217-newsmax-amg00217c3-lg-us-4270.playouts.now.amagi.tv/playlist/amg00217-newsmaxmediafast-newsmaxottall-lgus/playlist.m3u8"),
    _ch("NTD News", "https://images-0.rakuten.tv/storage/global-live-channel/translation/artwork/78d97b3f-db30-4818-b662-91787f23985a.jpeg", "https://amg17596-ntdtv-amg17596c1-rakuten-gb-6741.playouts.now.amagi.tv/playlist/amg17596-newtangdynastytelevision-ntdtv-rakutengb/playlist.m3u8"),
    _ch("The Hill", "https://tvpnlogopus.samsungcloud.tv/platform/image/sourcelogo/vc/00/02/34/US3300008FX_20260421T133803SQUARE.png", "https://linear-1178.frequency.stream/dist/lg-us/1178/hls/master/playlist.m3u8"),
    _ch("CNA", "https://i.imgur.com/awIDugE.png", "https://d2e1asnsl7br7b.cloudfront.net/7782e205e72f43aeb4a48ec97f66ebbe/index.m3u8"),
    _ch("Arirang TV", "https://i.imgur.com/kk2MdNC.png", "https://amdlive-ch01-ctnd-com.akamaized.net/arirang_1ch/smil:arirang_1ch.smil/playlist.m3u8"),
    _ch("Al Jazeera Arabic",     _L+"/united-kingdom/aljazeera-uk.png",          "https://live-hls-apps-aja-fa.getaj.net/AJA/01.m3u8"),
    _ch("Sky News Arabia",       _L+"/world-middle-east/sky-news-arabia-mea.png", "https://live-stream.skynewsarabia.com/c-horizontal-channel/horizontal-stream/index.m3u8"),
    _ch("Al Arabiya",            _L+"/united-arab-emirates/al-arabiya-ae.png",   "https://live.alarabiya.net/alarabiapublish/alarabiya.smil/playlist.m3u8"),
    _ch("Al Arabiya English",    _L+"/united-arab-emirates/al-arabiya-ae.png",   "https://live.alarabiya.net/alarabiapublish/english/playlist_dvr.m3u8"),
    _ch("Al Hadath",             _L+"/united-arab-emirates/al-arabiya-al-hadath-ae.png", "https://av.alarabiya.net/alarabiapublish/alhadath.smil/playlist.m3u8"),
    # 2026-09-24 owner: "همه را برام بیار" -- Arabic news channels, streams tested (playlist + segment) from home
    _ch("France 24 Arabic"      , "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/france/france-24-fr.png", "https://live.france24.com/hls/live/2037222-b/F24_AR_HI_HLS/master_5000.m3u8"),
    _ch("DW Arabic"             , "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/germany/dw-de.png", "https://dwamdstream103.akamaized.net/hls/live/2015526/dwstream103/master.m3u8"),
    _ch("Asharq News"           , "https://i.imgur.com/bqRC3sl.png", "https://live-news.asharq.com/asharq.m3u8"),
    _ch("Al Jazeera Mubasher"   , "https://i.imgur.com/DfJI4t5.png", "https://live-hls-apps-ajm-fa.getaj.net/AJM/index.m3u8"),
    _ch("TRT Arabi"             , "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/turkey/trt-arabi-tr.png", "https://tv-trtarabi.medya.trt.com.tr/master.m3u8"),
    _ch("Al Araby TV"           , "https://i.imgur.com/YMqWEe4.png", "https://live.kwikmotion.com/alaraby1live/alaraby_abr/playlist.m3u8"),
    _ch("Al Ghad"               , "https://i.imgur.com/ga6NXb9.png", "https://eazyvwqssi.erbvr.com/alghadtv/alghadtv.m3u8"),
    _ch("Al Masirah Mubasher (شبکه‌ی حوثی‌ها)", "https://i.imgur.com/V055t5e.png", "https://live2.cdnbridge.tv/AlmasirahMubasher/Mubasher_All/playlist.m3u8"),
    _ch("Al Manar (شبکه\u200cی حزب\u200cالله)", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/lebanon/al-manar-lb.png", "https://edge.fastpublish.me/live/index.m3u8"),
    _ch("Al Ekhbariya"          , "https://i.imgur.com/WcRlHQm.png", "https://shd-gcp-live.edgenextcdn.net/live/bitmovin-al-ekhbaria/297b3ef1cd0633ad9cfba7473a686a06/index.m3u8"),
    _ch("Roya TV"               , "https://i.imgur.com/WX80rty.png", "https://live.kwikmotion.com/royatvpublic/royatv.smil/playlist.m3u8"),
    # ponytail: Al Mayadeen has no replacement in tv-logo/tv-logos either; iptv-org's own logo instead
    _ch("Al Mayadeen",           "https://i.imgur.com/GtQOKeW.png",              "https://mdnlv.cdn.octivid.com/almdn/smil:mpegts.stream.smil/playlist.m3u8"),
    # ─── انگلیسی/بریتانیا ───────────────────────────────────────────────────
    _ch("BBC World News",        "http://schedulesdirect-api20141201-logos.s3.dualstack.us-east-1.amazonaws.com/stationLogos/s89542_dark_360w_270h.png", "https://vs-hls-push-ww-live.akamaized.net/x=4/i=urn:bbc:pips:service:bbc_news_channel_hd/t=3840/v=pv14/b=5070016/main.m3u8"),
    _ch("Sky News",              _P+"55b285cd2665de274553d66f/colorLogoPNG.png", "https://jmp2.uk/plu-55b285cd2665de274553d66f.m3u8"),
    _ch("GB News",               _S+"GBBB1600008R3_20250107T022831SQUARE.png",   "https://jmp2.uk/stvp-GBBB1600008R3"),
    # ─── آمریکا ──────────────────────────────────────────────────────────────
    _ch("CNN",                   _S+"GBBD8000016N_20260609T043642SQUARE.png",    "https://jmp2.uk/stvp-GBBD8000016N"),
    _ch("CNBC",                  _S+"GBBD3600001NO_20260317T034210SQUARE.png",   "https://jmp2.uk/stvp-GBBD3600001NO"),
    # 2026-10-01 owner: the Pluto (jmp2.uk/plu-...) Bloomberg showed only the logo on his devices (same Pluto quirk as the
    # ABC News Australia note below); replaced by Bloomberg's own official stream + the Samsung TV Plus feed (both tested).
    _ch("Bloomberg TV",          _P+"54ff7ba69222cb1c2624c584/colorLogoPNG_1756948295813.png", "https://www.bloomberg.com/media-manifest/streams/us.m3u8"),
    _ch("Bloomberg TV+ (Samsung)", _P+"54ff7ba69222cb1c2624c584/colorLogoPNG_1756948295813.png", "https://jmp2.uk/stvp-USAJ3400011A8"),
    # ponytail: removed by user request 2026-07-01 — reported not playing in TiviMate.
    # URL itself returns a valid-looking HLS master (200, #EXTM3U) from here, so this is
    # likely a device/session-specific Pluto/Samsung-TVPlus auth quirk, not a dead link —
    # the generic health check below can't catch it.
    # _ch("ABC News Australia",       _P+"6508be683a0d700008c534e4/colorLogoPNG.png", "https://jmp2.uk/plu-6508be683a0d700008c534e4.m3u8"),
    # ─── اروپا ───────────────────────────────────────────────────────────────
    _ch("DW English",            "https://www.dw.com/images/icons/favicon-540x540.png", "https://i.mjh.nz/.r/dw-news.m3u8"),
    # 2026-10-01 owner: Pluto Euronews showed only the logo -> Tubi's Euronews feed instead (tested)
    _ch("Euronews",              _P+"5ca1da6c593a5d78f0e7edce/colorLogoPNG.png", "https://live-manifest.production-public.tubi.io/live/c841471d-dc14-43fb-9ba5-c266e7edcce4/playlist.m3u8"),
    _ch("France 24",             _S+"GBBD1100002L5_20250107T030646SQUARE.png",   "https://jmp2.uk/stvp-GBBD1100002L5"),
    _ch("BFM TV",                _S+"CH500001V2_20251209T125744SQUARE.png",      "https://jmp2.uk/stvp-CH500001V2"),
    # ─── روسیه/چین ───────────────────────────────────────────────────────────
    _ch("RT International",      _L+"/international/russia-today-int.png",       "https://rt-glb.rttv.com/live/rtnews/playlist.m3u8"),
    _ch("CGTN",                  "https://images-1.rakuten.tv/storage/global-live-channel/translation/artwork/82a28e14-7f41-4a39-b6b9-57de69feb0ef.jpeg", "https://amg00405-rakutentv-cgtn-rakuten-i9tar.amagi.tv/master.m3u8"),
    # ─── آسیا ────────────────────────────────────────────────────────────────
    _ch("WION",                  _SU+"INBD4000058T_20260623T013446SQUARE.png",   "https://jmp2.uk/stvp-INBD4000058T"),
    _ch("India Today",           _SU+"INBC2800005X4_20260623T015135SQUARE.png",  "https://jmp2.uk/stvp-INBC2800005X4"),
    _ch("NDTV 24X7",             _SU+"INBC2800001D8_20260623T015302SQUARE.png",  "https://jmp2.uk/stvp-INBC2800001D8"),
    _ch("NHK World Full HD",     _L+"/international/nhk-world-hd-int.png",       "https://masterpl.hls.nhkworld.jp/hls/w/live/smarttv.m3u8"),
    # user request 2026-10-02: Arabic news channels from the ALMehdaly list (alive-checked by _alive like the rest)
    _ch('alhadath AUTO', '', 'https://shls-hadath-prod-dub.shahid.net/out/v1/0e1a306399c346faac4226aa0858f99b/index.m3u8'),
    _ch('Asharq News Channel', 'https://raw.github.com/ALMehdaly/picon/TV/AsharqNews.png', 'https://svs.itworkscdn.net/bloomberarlive/bloomberg.smil/playlist_dvr.m3u8'),
    _ch('Al Arabiya FHD', 'https://raw.github.com/ALMehdaly/picon/TV/AlArabiya.png', 'https://live.alarabiya.net/alarabiapublish/alarabiya_1080p/chunks.m3u8'),
    _ch('Sky News Arabia', 'https://raw.github.com/ALMehdaly/picon/TV/SkyNewsArabia.png', 'https://stream.skynewsarabia.com/ott/ott.m3u8'),
    _ch('Al Jazeera HD', 'https://i.imgur.com/DMg5VRh.png', 'https://live-hls-aja-ak.getaj.net/AJA/index.m3u8'),
    _ch('Al Jazeera HD', 'https://i.imgur.com/DMg5VRh.png', 'https://live-hls-web-aja-gcp.thehlive.com/AJA/index.m3u8'),
    _ch('Al Jazeera 2 HD', 'https://i.imgur.com/DMg5VRh.png', 'https://live-hls-web-aja2-gcp.thehlive.com/AJA2/index.m3u8'),
    _ch('Al Jazeera Mubasher HD', 'https://i.imgur.com/LK875fY.png', 'https://live-hls-web-ajm.getaj.net/AJM/index.m3u8'),
    _ch('BBC Arabic HD', 'https://i.imgur.com/3EKvZCD.png', 'https://vs-hls-pushb-ww.live.cf.md.bbci.co.uk/x=4/i=urn:bbc:pips:service:bbc_arabic_tv/t=3840/v=pv14/b=5070016/main.m3u8'),
    _ch('AL Mashhad HD', 'https://i.imgur.com/MNB0ppx.png', 'https://fastly.live.brightcove.com/6385343550112/ap-south-1/6313884884001/eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJob3N0IjoiaWR2d3RnLmVncmVzcy5qYXYzemwiLCJhY2NvdW50X2lkIjoiNjMxMzg4NDg4NDAwMSIsImVobiI6ImZhc3RseS5saXZlLmJyaWdodGNvdmUuY29tIiwiaXNzIjoiYmxpdmUtcGxheWJhY2stc291cmNlLWFwaSIsInN1YiI6InBhdGhtYXB0b2tlbiIsImF1ZCI6WyI2MzEzODg0ODg0MDAxIl0sImp0aSI6IjYzODUzNDM1NTAxMTIifQ.OXCUOblTM-ZkjiyDxPav01or3H6GE5cbGOp1qXlLERk/playlist-hls-dvr.m3u8'),
    _ch('RT Arabic HD', 'https://i.imgur.com/gwvFJyj.png', 'https://rt-arb.rttv.com/live/rtarab/playlist.m3u8'),
    _ch('DW Arabia HD', 'https://i.imgur.com/lRUGXdU.png', 'https://dwamdstream103.akamaized.net/hls/live/2015526/dwstream103/stream05/streamPlaylist.m3u8'),
    _ch('CNBC Arabiya', 'https://raw.github.com/ALMehdaly/picon/TV/CNBCArabiya.png', 'https://cnbc-live.akamaized.net/cnbc/master.m3u8'),
    _ch('AL Arabiya Business', 'https://raw.github.com/ALMehdaly/picon/TV/ALArabiyaBusiness.png', 'https://live.alarabiya.net/alarabiapublish/aswaaq.smil/playlist.m3u8'),
    _ch('Al Arabiya HD  sh', 'https://i.imgur.com/Ue2VZLn.png', 'https://shd-gcp-live.lg.mncdn.com/live/bitmovin-alarabiya/7f90de73d777d04f3dada92f90d35c44/index.m3u8'),
    _ch('Al Hadath HD sh', 'https://i.imgur.com/rZy3Sxq.png', 'https://shd-gcp-live.edgenextcdn.net/live/bitmovin-hadath/2ff87ec4c2f3ede35295a20637d9f8fd/index.m3u8'),
    _ch('BBC news skygo', 'https://i.imgur.com/vSz2WEp.png', 'https://cdn4.skygo.mn/live/disk1/BBC_News/HLSv3-FTA/BBC_News.m3u8'),
]


_HOUSTON_MAIN = [
    # Fox 26: Amagi CDN — stable, no token
    _hch("Fox 26 Houston",  _L+"/united-states/us-local/fox-26-kriv-us.png",  "https://cdn-uw2-prod.tsv2.amagi.tv/linear/amg00488-foxdigital-kriv-lgus/playlist.m3u8"),
]
_HOUSTON_CITY = [
    # HTV: Houston city government channels via Swagit — stable, no token
    _hch("HTV 1 Houston",   "https://www.houstontx.gov/htv/images/HTV-logo.png", "https://stream.swagit.com/live-edge/houstontx/smil:hd-16x9-2-a/playlist.m3u8"),
    _hch("HTV 2 Houston",   "https://www.houstontx.gov/htv/images/HTV-logo.png", "https://stream.swagit.com/live-edge/houstontx/smil:hd-16x9-2-b/playlist.m3u8"),
]

def load_houston_live():
    """Load dynamic Houston channels from houston_live.json (refreshed every 4h)."""
    try:
        with open("houston_live.json", encoding="utf-8") as f:
            data = json.load(f)
        return [_hch(v["name"], v["logo"], v["url"]) for v in data.values()]
    except FileNotFoundError:
        return []

def load_simay_live():
    """Load Simaye Azadi live channel from simay_live.json (refreshed every 4h)."""
    try:
        with open("simay_live.json", encoding="utf-8") as f:
            data = json.load(f)
        return [_ch(v["name"], v["logo"], v["url"]) for v in data.values()]
    except FileNotFoundError:
        return []

IRAN_ORG_SOURCES = [
    "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/ir.m3u",
    "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/ir_wnslive.m3u",
]

_IPTVORG_CHANNELS = "https://iptv-org.github.io/api/channels.json"
_IPTVORG_LOGOS = "https://iptv-org.github.io/api/logos.json"
_TVGID_RE = re.compile(r'tvg-id="([^"]*)"')
_TVGLOGO_RE = re.compile(r'tvg-logo="([^"]*)"')
_CATEGORY_ORDER = ["news", "sports", "general", "entertainment", "series", "movies",
                    "kids", "family", "animation", "music", "religious", "culture",
                    "documentary", "education", "business", "legislative", "shop"]

def load_iptvorg_meta():
    """id -> categories, id -> logo url — pulled fresh every build so new/changed
    entries in iptv-org's own database show up here automatically too."""
    try:
        channels = json.loads(fetch(_IPTVORG_CHANNELS))
    except Exception as e:
        print(f"iptv-org channels.json failed: {e}", flush=True)
        channels = []
    try:
        logos = json.loads(fetch(_IPTVORG_LOGOS))
    except Exception as e:
        print(f"iptv-org logos.json failed: {e}", flush=True)
        logos = []
    cat_by_id = {c["id"]: (c.get("categories") or []) for c in channels}
    logo_by_id = {}
    for l in logos:
        if l.get("feed") or not l.get("in_use") or l.get("format") == "SVG":
            continue
        logo_by_id.setdefault(l["channel"], l["url"])
    return cat_by_id, logo_by_id

# user request 2026-07-12: iptv-org has zero logos for these -- pulled from parsatv.com,
# downloaded and self-hosted here so they don't break if that site changes/goes down
_LOGOS = "https://cdn.jsdelivr.net/gh/Samhouston010/persian-tv@master/logos"
MANUAL_LOGO_OVERRIDES = {
    "FX1.ir":         f"{_LOGOS}/fx1.png",
    "FX2.ir":         f"{_LOGOS}/fx2.png",
    "AVAFamily.ir":   f"{_LOGOS}/avafamily.png",
    "AfraFilm.ir":    f"{_LOGOS}/afrafilm.jpg",
    "CafeFilm.ir":    f"{_LOGOS}/cafefilm.png",
    "GrandCinema.tr": f"{_LOGOS}/grandcinema.png",
    "HomePlus.ir":    f"{_LOGOS}/homeplus.jpg",
    "ICCplus.us":     f"{_LOGOS}/icc.png",
    "MetaFilmTV.ir":  f"{_LOGOS}/metafilm.jpg",
    "PMCRoyale.ae":   f"{_LOGOS}/pmcroyale.png",
    "icnet3.ca":      f"{_LOGOS}/icnet3.png",
    "AraxTV.ir":      f"{_LOGOS}/araxtv.png",
    "ArkoTV.ir":      f"{_LOGOS}/arkotv.jpg",
    "ArvanTV.ir":     f"{_LOGOS}/arvantv.png",
    "ClassicTV.ir":   f"{_LOGOS}/classictv.png",
    "DatisTV.ir":     f"{_LOGOS}/datis.png",
    "DejTV.ir":       f"{_LOGOS}/dejtv.jpg",
    "KhabarbinTV.ir": f"{_LOGOS}/khabarbin.png",
    "SetarehTV.uk":   f"{_LOGOS}/setarehtv.png",
    "ZedTV.ir":       f"{_LOGOS}/zedtvpersian.jpg",
    "GoldStar.ir":    "https://i.imgur.com/4ySO71h.png",  # iptv-org GoldstarTV.de (2026-09-26)
}

def _fill_logo(extinf, logo_by_id):
    """Only fills a logo when tvg-id matches iptv-org AND we don't already have one —
    never overrides logos we've hand-picked elsewhere in this file."""
    m = _TVGID_RE.search(extinf)
    if not m or not m.group(1):
        return extinf
    logo = logo_by_id.get(m.group(1).split("@")[0])
    if not logo:
        return extinf
    lm = _TVGLOGO_RE.search(extinf)
    if lm:
        return extinf if lm.group(1) else _TVGLOGO_RE.sub(f'tvg-logo="{logo}"', extinf, count=1)
    return extinf.replace('tvg-id="', f'tvg-logo="{logo}" tvg-id="', 1)

# Persiana Group's own channel logos are 1500-3000px SQUARES, which show up as a small square in
# the middle of a wide Live TV tile. logos/persiana/<name>.png are the same artwork re-cut as
# 2.4:1 rounded plates (brand colour + the mark and name enlarged) so they fill the tile like
# Tubi's do. Only swapped when the file exists, so a new channel keeps its original logo.
_PERSIANA_LOGO_RE = re.compile(r'https?://(?:www\.)?persianagroup\.tv/assets/logos/([a-z0-9-]+)\.png')
_PERSIANA_WIDE = "https://cdn.jsdelivr.net/gh/Samhouston010/persian-tv@master/logos/persiana/%s.png"
def _wide_persiana_logo(extinf):
    here = os.path.dirname(os.path.abspath(__file__))
    return _PERSIANA_LOGO_RE.sub(
        lambda m: _PERSIANA_WIDE % m.group(1) if os.path.exists(os.path.join(here, "logos", "persiana", m.group(1) + ".png")) else m.group(0),
        extinf)

def _channel_category(extinf, cat_by_id):
    m = _TVGID_RE.search(extinf)
    cats = cat_by_id.get(m.group(1).split("@")[0], []) if m else []
    for i, cat in enumerate(_CATEGORY_ORDER):
        if cat in cats:
            return i
    return len(_CATEGORY_ORDER)

# 2026-09-09: iptv-org's own URL for each of these was dead (confirmed by this
# file's own "Iran (iptv-org): dropped dead" build log), found live replacements
# in shayanline/iptv-iran's health-checked data. Only kept the ones a direct curl
# from here actually confirmed live right now -- shayanline listed more (Press TV,
# Al Alam, Iran Press, SNN TV, 4 Music, Bravo Farsi TV, Datis TV, EPlanet TV,
# Persiana Medical) but those either 000'd or 404'd here, likely Iran-hosted
# domains unreachable from this network specifically -- left dead rather than
# guess, matches this project's zero-tolerance-for-unverified standard. Applied
# before _alive() so these just go through the exact same check as everything
# else, no special-casing. Keyed by the exact display name iptv-org uses.
IRAN_ORG_URL_OVERRIDES = {
    "VOA Persian": "https://voa-ingest.akamaized.net/hls/live/2033876/tvmc07/playlist.m3u8",
    "Hispan TV": "https://live.presstv.co.uk/hls/hispantv_5_482/index.m3u8",
    "iFilm 2": "https://live.presstv.co.uk/hls/ifilm2_4_482/index.m3u8",
    "iFilm Arabic": "https://live.presstv.co.uk/hls/ifilmar_4_482/index.m3u8",
    "iFilm English": "https://live.presstv.co.uk/hls/ifilmen_4_482/index.m3u8",
    "YourTime TV": "https://live.yourtime.tv/hls/stream.m3u8",
    "Navahang TV": "https://hls.navahang.live/hls/stream.m3u8",
    "Persiana Cinema": "https://cinehls.persiana.live/hls/stream.m3u8",
    "Persiana Travel": "https://ptravelhls.persiana.live/hls/stream.m3u8",
}

# 2026-09-24 owner: "every Persian-language channel I do not have, into ایران" -- from iptv-org languages/fas.m3u,
# de-duplicated against the whole playlist (incl. Persian names), streams tested; alive-checked every build.
FAS_LANG_EXTRA = [
    ("4Kurd", "", "https://4kuhls.persiana.live/hls/stream.m3u8"),
    ("Al-Mahdi TV", "https://i.imgur.com/S1YM83i.png", "https://iptv.almahditv.com/almahditv/playlist.m3u8"),
    ("Atrina TV", "", "https://atrihls.wns.live/hls/stream.m3u8"),
    ("Bravo Farsi TV", "https://i.ibb.co/yynxRTS/Bravo-Farsi.jpg", "https://bravoohls.wns.live/hls/stream.m3u8"),
    ("Channel One", "https://i.imgur.com/igskUo0.png", "https://pemirateshls.persiana.live/hls/stream.m3u8"),
    ("EPlanet TV", "", "https://eplhls.wns.live/hls/stream.m3u8"),
    ("Iran Nama", "", "https://iran613hls.wns.live/hls/stream.m3u8"),
    ("Iran Press", "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d7/%D9%84%D9%88%DA%AF%D9%88_%D8%A7%DB%8C%D8%B1%D8%A7%D9%86_%D9%BE%D8%B1%D8%B3.jpg/960px-%D9%84%D9%88%DA%AF%D9%88_%D8%A7%DB%8C%D8%B1%D8%A7%D9%86_%D9%BE%D8%B1%D8%B3.jpg", "https://live.presstv.ir/hls/presstv_5_482/index.m3u8"),
    ("IraneFarda TV", "https://i.imgur.com/ixgcgZY.png", "https://iranefardalive.com/stream/live.m3u8"),
    ("Marjaeyat TV Persian", "https://i.imgur.com/fCj05f0.png", "https://livefa.marjaeyattv.com/mtv_fa/playlist.m3u8"),
    ("NewFlix", "", "https://newfhls.wns.live/hls/stream.m3u8"),
    ("Nour TV", "https://upload.wikimedia.org/wikipedia/en/8/8c/Nourtv_logo.jpg", "https://cdn.bestream.io:19360/elfaro4/elfaro4.m3u8"),
    ("Tin TV", "https://i.imgur.com/hMqGs94.png", "https://tulixcdn.akamaized.net/tintv6/tintv/tintv/playlist.m3u8"),
]

# Owner's permanent group moves (channel name -> group), applied to the final playlist whatever source the
# channel comes from (parsatv / iptv-org / ...), so the daily rebuild never puts it back. 2026-09-24.
GROUP_MOVES = {
    "Iran Wire TV": "📰 خبر",
    "Setareh TV": "📰 خبر",
}


def _apply_group_moves(lines):
    out = []
    for line in lines:
        if line.startswith("#EXTINF"):
            target = GROUP_MOVES.get(line.rsplit(",", 1)[-1].strip())
            if target:
                line = re.sub(r'group-title="[^"]*"', f'group-title="{target}"', line, count=1)
        out.append(line)
    return out


def fetch_iran_org(cat_by_id, logo_by_id):
    """Iran channels from iptv-org/iptv — re-fetched and re-checked every build,
    so channels iptv-org adds show up automatically and ones that stop loading drop out.
    Sorted by category (news/sports/movies/music/...) so same-type channels sit together
    within the single ایران group, per user request."""
    entries = []
    for url in IRAN_ORG_SOURCES:
        try:
            text = fetch(url).decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"Iran org source failed ({url}): {e}", flush=True)
            continue
        entries.extend(extract(text, "ایران"))
    # moved to end of پرشیانا per user request 2026-07-11 -- keep out of this group too
    entries = [e for e in entries if not any(tid in e[0] for tid in _PERSIANA_EXTRA_IDS)]
    entries = [(extinf, IRAN_ORG_URL_OVERRIDES.get(extinf.rsplit(",", 1)[-1].strip(), stream))
               for extinf, stream in entries]
    entries = _alive(entries, "Iran (iptv-org)")
    entries = [(_fill_logo(extinf, logo_by_id), stream) for extinf, stream in entries]
    entries.sort(key=lambda e: _channel_category(e[0], cat_by_id))
    return entries


# israel-tv's default branch is "main", not "master" -- that repo has no
# "master" branch at all, yet the old master/ URL kept returning 200 with
# stale cached content via raw.githubusercontent's CDN instead of a clean
# 404, so a real source-level channel removal there silently never
# propagated here (found live 2026-09-14 removing Channel 24/Eretz
# Nehederet -- their bytes kept showing up here long after they were
# actually gone from the main branch).
ISRAEL_M3U = "https://raw.githubusercontent.com/Samhouston010/israel-tv/main/israel.m3u"
# 2026-09-09: the old et=ngt/Akamai-token trick (KESHET12_WORKER, a Cloudflare
# Worker) is dead -- confirmed the underlying Akamai stream id (2033791/k12)
# itself is frozen on a stale May 2025 snapshot with #EXT-X-ENDLIST, even when
# bypassing the worker and generating a fresh token directly from
# mass.mako.co.il (other Keshet ids like Channel 24 are still alive, so this
# is specific to Keshet 12's own id, not our worker or Mako's CDN broadly).
# Replaced with a public relay (found in RokuIL/Live-From-Israel's playlist,
# an actively-maintained community list) that re-serves the real live feed
# with no token/geo-lock at all -- confirmed live segments with real
# timestamps. No custom User-Agent needed (tested with several, all worked).
KESHET12_URL = "http://stream.mcquack.net/294/index.m3u8"

ISRAEL_SKIP = {"Kan Kids", "Keshet 12 DVR", "N12 News", "Keshet 12 CC"}
# 2026-09-09: unlike the 2026-08-22 case below (a stale-token problem, since
# fixed), these three are dead at the origin itself -- confirmed with a fresh
# token straight from mass.mako.co.il (same method as KESHET12_URL above):
# Keshet 12 DVR (same id 2033791 as the main channel) returns the identical
# frozen May-2025/#EXT-X-ENDLIST snapshot; N12 News (2103938) and Keshet 12 CC
# (2035325) both return a generic/fallback manifest (byte-identical between
# the two, different stream ids) whose segments 404. No working replacement
# found (checked RokuIL's list, a web search) -- user said drop them if they
# can't be fixed. Channel 24/Eretz Nehederet are unaffected, still alive.
# ponytail: Keshet 12 DVR/N12 News/Keshet 12 CC/Channel 24/Eretz Nehederet un-skipped
# 2026-08-22 -- they were dropped while israel-tv's GitHub Actions push was silently
# failing (fixed same day, see israel-tv repo), leaving them stuck on expired tokens.
# Tokens are fresh again now that the push works.

# 2026-09-09: tvg-id for the subset of these Israel/Roku-US channels that a
# free public XMLTV source actually has real programme data for -- the
# Nimbus app fetches these files directly (US2/IL1 from epgshare01.online,
# the third from RokuIL's own repo -- the same source used for the Keshet 12
# stream fix, also publishes a combined WGP-sourced guide.xml at
# EPG/WGP/guide.xml, auto-updated multiple times a day, that covers Kan 11/
# Keshet 12/Reshet 13 by their exact plain-text channel names) and matches
# by this id (EpgRepository.kt), so nothing else needs to happen here beyond
# tagging the right id on the right channel. Checked every candidate by hand
# against the real files before adding it here; i24 stays on epgshare01 IL1
# rather than RokuIL's guide.xml (which only has one generic "i24" channel,
# not split by language like our three do) -- the generic "FOX Sports"/
# "FOX 5 New York" mirrors genuinely have no confident id match anywhere
# checked (would risk showing the wrong channel's schedule), left unmapped.
EPG_ID_MAP = {
    "Kan 11": "Kan 11",
    "Keshet 12": "Keshet 12",
    "Reshet 13": "Reshet 13",
    "i24 News Hebrew": "עברית.i24.il",
    "i24 News English": "i24NEWS.ENGLISH.il",
    "i24 News Arabic": "i24NEWS.ARABIC.il",
    "Fox News Channel": "Fox.News.Channel.HD.us2",
    "FOX Sports 1": "FS1.Fox.Sports.1.HD.us2",
    "FOX Sports 2": "FS2.Fox.Sports.2.HD.us2",
    "NFL Channel": "NFL.Network.HD.us2",
    "MLB": "MLB.Network.HD.us2",
    "MLB Channel": "MLB.Network.HD.us2",
    "Yes Network": "Yes.Network.us2",
    "NBC Sports NOW": "NBC.Sports.Now.us2",
}

def _with_epg_id(extinf, name):
    tvg_id = EPG_ID_MAP.get(name)
    if not tvg_id:
        return extinf
    return extinf.replace("#EXTINF:-1 ", '#EXTINF:-1 tvg-id="%s" ' % tvg_id, 1)

def fetch_israel():
    text = fetch(ISRAEL_M3U).decode("utf-8", errors="ignore")
    entries = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("#EXTINF"):
            name = line.rsplit(",", 1)[-1].strip()
            i += 1
            while i < len(lines) and lines[i].startswith("#"):
                i += 1
            if name in ISRAEL_SKIP:
                i += 1
                continue
            if i < len(lines):
                extinf = re.sub(r'group-title="[^"]*"', 'group-title="\U0001f4e1 اسرائیل"', line)
                url = lines[i].strip()
                if "mako-streaming.akamaized.net/direct/hls/live/2033791/k12/index.m3u8" in url:
                    url = KESHET12_URL
                extinf = _with_epg_id(extinf, name)
                entries.append((extinf, url))
        i += 1
    return entries


ROKU_US_M3U = "https://raw.githubusercontent.com/RokuIL/Live-From-Israel/master/playlist.m3u8"

def _sch(name, logo, stream):
    return ('#EXTINF:-1 group-title="\U0001f3c8 اسپرت" tvg-logo="%s",%s' % (logo, name), stream)

# 2026-09-09: despite the repo's name, its actual Israeli channels
# (Kan 11/Keshet 12/Reshet 13) are already covered by fetch_israel() above --
# this pulls in the REST of the list instead (user request), a grab-bag of US
# News/Sports channels, split into خبر/اسپرت by the source's own group-title.
# Several channels list multiple mirror URLs back to back under the same
# tvg-name -- _alive() prunes dead ones, then we keep just the first alive
# mirror per name. Fetched fresh on every daily build, same as fetch_israel(),
# so it tracks whatever the source currently has with no extra script.
# User confirmed 2026-09-14 this specific mirror doesn't play on the TV
# app despite the stream itself being fine -- a transient TV-side network
# blip at the time, but the user asked to just remove it from the playlist
# rather than keep it ("اون شبکه را از پلی‌لیست پاک کن"). Excluded by
# name here (not just deleted from playlist.m3u) since fetch_roku_us()
# re-pulls this source fresh on every build -- a plain output edit would
# have been silently undone by the next scheduled run.
SKIP_ROKU_US_NAMES = {"FOX 5 New York NY (WNYW)"}

def fetch_roku_us():
    text = fetch(ROKU_US_M3U).decode("utf-8", errors="ignore")
    lines = text.splitlines()
    maker = {"US News": _ch, "Sports": _sch}
    raw = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("#EXTINF"):
            m = re.search(r'group-title="([^"]*)"', line)
            group = m.group(1) if m else ""
            m = re.search(r'tvg-logo="([^"]*)"', line)
            logo = m.group(1) if m else ""
            name = line.rsplit(",", 1)[-1].strip()
            i += 1
            while i < len(lines) and lines[i].startswith("#"):
                i += 1
            if i < len(lines) and lines[i].strip() and group in maker and name not in SKIP_ROKU_US_NAMES:
                extinf, stream = maker[group](name, logo, lines[i].strip())
                raw.append((_with_epg_id(extinf, name), stream))
        i += 1
    raw = _alive(raw, "Roku US News/Sports")
    seen = set()
    entries = []
    for extinf, stream in raw:
        name = extinf.rsplit(",", 1)[-1]
        if name in seen:
            continue
        seen.add(name)
        entries.append((extinf, stream))
    return entries


def fetch_ted_direct(workers=20):
    """TED Talks grouped by topic from www.ted.com (curator-approved list)."""
    curator_url = "https://www.ted.com/sitemaps/talks-curator-approved.xml.gz"
    try:
        req = urllib.request.Request(curator_url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30) as r:
            data = gzip.decompress(r.read())
        slugs = set(re.findall(r"ted\.com/talks/([^<\"]+)</loc>", data.decode("utf-8", errors="ignore")))
    except Exception as e:
        print(f"TED curator sitemap: {e}", flush=True)
        return []
    print(f"TED slugs: {len(slugs)}", flush=True)

    # topics to skip as group (meta-categories, not subject areas)
    _SKIP_TOPICS = {"TEDx", "TED Fellows", "TEDx Talks", "Best of the Web",
                    "TED-Ed", "TEDMED", "TED Prize", "TED Residency",
                    "The Audacious Project", "TED Connects", "TED Books",
                    "TED Membership", "TED Idea Search", "TED en Español",
                    "Countdown", "Ideas studio", "Demo"}

    def get_talk(slug):
        try:
            req = urllib.request.Request(
                f"https://www.ted.com/talks/{slug}",
                headers={**HEADERS, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=15) as r:
                html = r.read().decode("utf-8", errors="ignore")
            hls_m = re.search(r"(https://hls\.ted\.com/[^\s\"'<>]+\.m3u8)", html)
            if not hls_m:
                return None
            hls = hls_m.group(1)
            title_m = re.search(r"<title[^>]*>([^|<]+)", html)
            thumb_m = re.search(r"(https://(?:pi|pu)\.tedcdn\.com/[^\s\"'<>]+\.jpg)", html)
            t = title_m.group(1).strip() if title_m else slug.replace("_", " ").title()
            img = thumb_m.group(1) if thumb_m else ""
            # pick first topic that's a real subject area
            all_topics = re.findall(r'"name":"([^"]+)","slug"', html)
            topic = next((tp for tp in all_topics if tp not in _SKIP_TOPICS), None)
            topic = topic.title() if topic else "TED Talks"
            group = f"\U0001f3a4 TED • {topic}"
            if re.search(r'hrefLang="fa"', html):
                t = "\U0001f1ee\U0001f1f7 " + t
            return (f'#EXTINF:-1 group-title="{group}" tvg-logo="{img}",{t}', hls)
        except Exception:
            return None

    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for fut in as_completed({pool.submit(get_talk, s): s for s in slugs}):
            r = fut.result()
            if r:
                results.append(r)
    print(f"TED Talks: {len(results)}", flush=True)
    return results





# user request 2026-11-13: Australian channels (same 53 as the Persiana playlist Worker's AU_EXTRA), from matthuisman's
# i.mjh.nz redirector links. Each was frame-checked from a US IP that day; Channel 9 x7 / Seven / SBS are geo-locked and
# 10 Drama / 10 Comedy fail on their AES key outside Australia, so they are left out. _au_alive() re-checks every build.
AU_GROUP = "🇦🇺 استرالیا"
AU_CHANNELS = [  # (name, logo, stream, tvg-id)
    ("ABC TV", "https://i.mjh.nz/.images/abc-nsw.png", "https://c.mjh.nz/abc-nsw.m3u8", "mjh-abc-nsw"),
    ("ausbiz", "https://i.mjh.nz/.images/auto-ausbiz-fast-b12203.png", "https://i.mjh.nz/.r/ausbiz-fast.m3u8", "mjh-ausbiz-fast"),
    ("Seinfeld", "https://imageresizer.static9.net.au/yKlUxIHgYC5cpCmL1DYpRCQ6w4o=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2024%2F04%2F585342%2Fgroup-61657.png", "https://i.mjh.nz/.r/seinfeld-fast.m3u8", "mjh-seinfeld-fast"),
    ("9Crime", "https://imageresizer.static9.net.au/OwBWBtMcLMF5vBP09k6w4LneJQM=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2024%2F04%2F585343%2Fgroup-61566.png", "https://i.mjh.nz/.r/9crime-fast.m3u8", "mjh-9crime-fast"),
    ("The Block 24/7", "https://imageresizer.static9.net.au/Mj-NaVq7oZgtzt2bf55lkLIfyuQ=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2024%2F08%2F623508%2Ftheblock_squircle.png", "https://i.mjh.nz/.r/the-block-247-fast.m3u8", "mjh-the-block-247-fast"),
    ("Taronga 24/7", "https://imageresizer.static9.net.au/HvEyaXfq57tpzSGiLjqejGDiyA8=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2026%2F06%2F779914%2Ftaronga_squircle.png", "https://i.mjh.nz/.r/taronga-247-fast.m3u8", "mjh-taronga-247-fast"),
    ("9Mystery&Paranormal", "https://imageresizer.static9.net.au/1l9r5t0Fkyry61l_5eKpIxtv0SE=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2025%2F04%2F685323%2Fmp_squircle.png", "https://i.mjh.nz/.r/9mysteryparanormal-fast.m3u8", "mjh-9mysteryparanormal-fast"),
    ("Married At First Sight", "https://imageresizer.static9.net.au/OCF69HZLp4AWm0cGB8bvgx4U8mQ=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2024%2F04%2F585176%2Fsquircle_mafs.png", "https://i.mjh.nz/.r/married-at-first-sight-fast.m3u8", "mjh-married-at-first-sight-fast"),
    ("Dance Moms 24/7", "https://imageresizer.static9.net.au/OKBRw5HKp9hAAVX3XM-A1HrVRug=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2024%2F04%2F585178%2Fsquircle_dancemoms.png", "https://i.mjh.nz/.r/dance-moms-247-fast.m3u8", "mjh-dance-moms-247-fast"),
    ("LMN", "https://imageresizer.static9.net.au/GfA3WNoMOfZbJOqJeq-UrX5nsdk=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2024%2F12%2F658518%2Fgroup-61484.png", "https://i.mjh.nz/.r/lmn-fast.m3u8", "mjh-lmn-fast"),
    ("H2", "https://imageresizer.static9.net.au/OxADVUkSO8Xp2ATCSJmMsa0gcDE=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2025%2F04%2F684622%2Fh2_squircle.png", "https://i.mjh.nz/.r/h2-fast.m3u8", "mjh-h2-fast"),
    ("60 Minutes Australia", "https://imageresizer.static9.net.au/kufGcZyXI7lNm32WrMV86xPNAnk=/768x0/https%3A%2F%2Fvms-tv-images-prod.s3-ap-southeast-2.amazonaws.com%2F2024%2F04%2F585173%2Fsquircle_60mins.png", "https://i.mjh.nz/.r/60-minutes-australia-fast.m3u8", "mjh-60-minutes-australia-fast"),
    ("Thank God You're Here", "https://10.com.au/ip/s3/2025/08/19/9cde4af8ad28a81defc2e020775ff74f-1390978.png?image-profile=logo", "https://i.mjh.nz/.r/10-thankgodyourehere.m3u8", "mjh-10-thankgodyourehere"),
    ("True Stories", "https://10.com.au/ip/s3/2022/09/22/bf31efb3f5efe008cc774909b0cef282-1181809.png?image-profile=logo", "https://i.mjh.nz/.r/10-true-stories.m3u8", "mjh-10-true-stories"),
    ("The Only Way Is Essex", "https://10.com.au/ip/s3/2024/10/21/644463c986545838587c1b800be3da68-1345463.png?image-profile=logo", "https://i.mjh.nz/.r/10-theonlywayisessex.m3u8", "mjh-10-theonlywayisessex"),
    ("MasterChef", "https://10.com.au/ip/s3/2022/09/02/3fff1b47f7c01770b7f0f319770d5362-1177252.png?image-profile=logo", "https://i.mjh.nz/.r/10-masterchef.m3u8", "mjh-10-masterchef"),
    ("MTV Ridiculousness", "https://10.com.au/ip/s3/2024/02/19/6a7d740896d031b59c9d33d0e6dff544-1298686.png?image-profile=logo", "https://i.mjh.nz/.r/10-mtvridiculousness.m3u8", "mjh-10-mtvridiculousness"),
    ("Have You Been Paying Attention?", "https://10.com.au/ip/s3/2024/12/17/20963e84ceedc64212b60c21c883e5c4-1356262.png?image-profile=logo", "https://i.mjh.nz/.r/10-haveyoubeenpayingattention.m3u8", "mjh-10-haveyoubeenpayingattention"),
    ("The Cheap Seats", "https://10.com.au/ip/s3/2025/08/08/47006754904d1d36520e76157ecbfb41-1390280.png?image-profile=logo", "https://i.mjh.nz/.r/10-cheapseats.m3u8", "mjh-10-cheapseats"),
    ("Adult Animation", "https://10.com.au/ip/s3/2024/03/21/fb3a87d8a0126b81727106f43c2a2aef-1304705.png?image-profile=logo", "https://i.mjh.nz/.r/10-adultanimation.m3u8", "mjh-10-adultanimation"),
    ("Becker", "https://10.com.au/ip/s3/2023/06/28/e0449ed804aaacb1de64f87d94912dd3-1246030.png?image-profile=logo", "https://i.mjh.nz/.r/10-becker.m3u8", "mjh-10-becker"),
    ("Rush", "https://10.com.au/ip/s3/2023/01/24/082f00086b990e915cd774644d67484c-1213111.png?image-profile=logo", "https://i.mjh.nz/.r/10-aussiedramapopup.m3u8", "mjh-10-aussiedramapopup"),
    ("Prisoner: Cell Block H", "https://10.com.au/ip/s3/2022/09/26/b6430b0f79d6b4c9fc5c6ea295bbae03-1182444.png?image-profile=logo", "https://i.mjh.nz/.r/10-prisoner-cell-block-h.m3u8", "mjh-10-prisoner-cell-block-h"),
    ("Next Top Model", "https://10.com.au/ip/s3/2026/08/04/7b46b0620b6c96c6afcd7c47bf356f79-1448048.png?image-profile=logo", "https://i.mjh.nz/.r/10-nexttopmodel.m3u8", "mjh-10-nexttopmodel"),
    ("World Of Survivor", "https://10.com.au/ip/s3/2024/09/24/6a7955dee63fad795d40332b9cfbf8ce-1340644.png?image-profile=logo", "https://i.mjh.nz/.r/10-world-of-survivor.m3u8", "mjh-10-world-of-survivor"),
    ("MTV The Shores", "https://10.com.au/ip/s3/2023/07/11/3901f5c4522a0c36cfed8630ab781a5e-1248401.png?image-profile=logo", "https://i.mjh.nz/.r/10-mtv-the-shores.m3u8", "mjh-10-mtv-the-shores"),
    ("Embarrassing Bodies", "https://10.com.au/ip/s3/2024/10/21/f315a8cda9494cc30e29fdba87430ff8-1345391.png?image-profile=logo", "https://i.mjh.nz/.r/10-embarrassing-bodies.m3u8", "mjh-10-embarrassing-bodies"),
    ("Medical Emergency", "https://10.com.au/ip/s3/2023/06/28/115b6796134f1e983f41c224c31cc7c9-1246084.png?image-profile=logo", "https://i.mjh.nz/.r/10-medical-emergency.m3u8", "mjh-10-medical-emergency"),
    ("Crime Time", "https://10.com.au/ip/s3/2024/09/25/c27b803a4128c5b097cd3a23e1be973c-1341004.png?image-profile=logo", "https://i.mjh.nz/.r/10-crime-time.m3u8", "mjh-10-crime-time"),
    ("Crime Hunters", "https://10.com.au/ip/s3/2024/03/06/cb69de15e7b8989a218ad25b7f6547ef-1301820.png?image-profile=logo", "https://i.mjh.nz/.r/10-crime-hunters.m3u8", "mjh-10-crime-hunters"),
    ("Anthony Bourdain: Parts Unknown", "https://10.com.au/ip/s3/2025/05/26/cbf83588f02110ded81566ecc62e2f0e-1380501.png?image-profile=logo", "https://i.mjh.nz/.r/10-anthonybourdain.m3u8", "mjh-10-anthonybourdain"),
    ("Wildest", "https://10.com.au/ip/s3/2026/04/28/230f46ab9b55bdb4f98a00f616d8b0a2-1424324.png?image-profile=logo", "https://i.mjh.nz/.r/10-wildest.m3u8", "mjh-10-wildest"),
    ("Thriller Movies", "https://10.com.au/ip/s3/2024/04/01/86e45216ee9df7d873e393dccb379d94-1306209.png?image-profile=logo", "https://i.mjh.nz/.r/10-seasonalmovies.m3u8", "mjh-10-seasonalmovies"),
    ("Nick Jr Club", "https://10.com.au/ip/s3/2024/06/06/d14509f218578984e3a6f6f34f0ee12c-1319009.png?image-profile=logo", "https://i.mjh.nz/.r/10-nick-jr.m3u8", "mjh-10-nick-jr"),
    ("SpongeBob SquarePants", "https://10.com.au/ip/s3/2024/05/27/ee4d9694aa3f7a2fe97b6f18aa773b88-1316803.png?image-profile=logo", "https://i.mjh.nz/.r/10-spongebobsquarepants.m3u8", "mjh-10-spongebobsquarepants"),
    ("NickToons 90s", "https://10.com.au/ip/s3/2024/06/07/a1aaf63737e7d2076759dd850b58471a-1319376.png?image-profile=logo", "https://i.mjh.nz/.r/10-nicktoons-90s.m3u8", "mjh-10-nicktoons-90s"),
    ("NickTeen", "https://10.com.au/ip/s3/2024/06/04/ecc540be818b29d753e036e046028a27-1318595.png?image-profile=logo", "https://i.mjh.nz/.r/10-nickteen.m3u8", "mjh-10-nickteen"),
    ("ABC Kids", "https://i.mjh.nz/.images/abc-kids.png", "https://c.mjh.nz/abc-kids.m3u8", "mjh-abc-kids"),
    ("ABC Entertains", "https://cdn.iview.abc.net.au/thumbs/256/6_Entertains_C-1054_iview_LivestreamOn_2000x2000_new.png", "https://c.mjh.nz/abc-me.m3u8", "mjh-abc-me"),
    ("ABC NEWS", "https://i.mjh.nz/.images/abc-news.png", "https://c.mjh.nz/abc-news.m3u8", "mjh-abc-news"),
    ("GOOD.", "https://i.mjh.nz/.images/good-dot.png", "https://c.mjh.nz/good-dot.m3u8", "mjh-good-dot"),
    ("Christmas Movies", "https://10.com.au/ip/s3/2025/11/24/9e410ae2839bab3195b8faa894027f1e-1401189.png?image-profile=logo", "https://i.mjh.nz/.r/10-christmasmovies.m3u8", "mjh-10-christmasmovies"),
    ("COPS", "https://10.com.au/ip/s3/2025/03/30/6fadf0873ac36ecacdc63ed8bba4cf3d-1371071.png?image-profile=logo", "https://i.mjh.nz/.r/10-cops.m3u8", "mjh-10-cops"),
    ("Dallas Cowboy Cheerleaders: Making The Team", "https://10.com.au/ip/s3/2026/10/13/0908d845bb84c3146f50501d394ca2a6-1466626.png?image-profile=logo", "https://i.mjh.nz/.r/10-dallascheerleaders.m3u8", "mjh-10-dallascheerleaders"),
    ("Diagnosis Murder", "https://10.com.au/ip/s3/2023/06/28/5f85fc3d794a167630b935cb639abcc3-1246005.png?image-profile=logo", "https://i.mjh.nz/.r/10-diagnosismurder.m3u8", "mjh-10-diagnosismurder"),
    ("48 Hours", "https://10.com.au/ip/s3/2023/06/28/7dd910de29f31095b69e17f1da8f3f0e-1245997.png?image-profile=logo", "https://i.mjh.nz/.r/10-forty-eight-hours.m3u8", "mjh-10-forty-eight-hours"),
    ("Ghost Hunters", "https://10.com.au/ip/s3/2024/02/20/6a0f5d5002748886ee7b1936f996a304-1298978.png?image-profile=logo", "https://i.mjh.nz/.r/10-ghosthunters.m3u8", "mjh-10-ghosthunters"),
    ("The Graham Norton Show", "https://10.com.au/ip/s3/2023/07/12/bcb38e1591564d24894210f4abd02423-1248623.png?image-profile=logo", "https://i.mjh.nz/.r/10-grahamnorton.m3u8", "mjh-10-grahamnorton"),
    ("NickToons", "https://10.com.au/ip/s3/2024/06/04/f2f7c4166d8450351c2ae5d8b28c769e-1318512.png?image-profile=logo", "https://i.mjh.nz/.r/10-nicktoons.m3u8", "mjh-10-nicktoons"),
    ("Sitcom Central", "https://10.com.au/ip/s3/2026/11/03/9b6127d5c344faf363a70b45ecbe827f-1470465.png?image-profile=logo", "https://i.mjh.nz/.r/10-sitcomcentral.m3u8", "mjh-10-sitcomcentral"),
    ("Undercover Boss", "https://10.com.au/ip/s3/2024/10/21/45e53866fa7cd6757ddf34e52e7a9262-1345397.png?image-profile=logo", "https://i.mjh.nz/.r/10-undercoverboss.m3u8", "mjh-10-undercoverboss"),
    ("Al Jazeera", "https://i.mjh.nz/.images/al-jazeera.png", "https://i.mjh.nz/.r/al-jazeera.m3u8", "mjh-al-jazeera"),
    ("Bloomberg TV", "https://i.mjh.nz/.images/bloomberg-tv.png", "https://i.mjh.nz/.r/bloomberg-tv.m3u8", "mjh-bloomberg-tv"),
    # user request 2026-11-15 («بدون محدودیت جغرافیایی پیدا کن»): GitHub hunt, real frame from a US IP -> Sky Racing 1/2 (public Wowza
    # relay). Seven / 9 / 10 / 10 Drama / 10 Comedy copies found there all need an AES key that 403/404s outside Australia (the frames
    # that came through were unencrypted Google DAI ad pods), so none of them is geo-free.
    ("Sky Racing 1", "", "https://636ffd31f0e12.streamlock.net/RacingStream1/RacingStream1/playlist.m3u8", "skyracing1"),
    ("Sky Racing 2", "", "https://636ffd31f0e12.streamlock.net/RacingStream2/RacingStream2/playlist.m3u8", "skyracing2"),
]
AU_EPG = "https://i.mjh.nz/au/all/epg.xml.gz"


def _au_alive(url):
    """Deeper than _shallow_alive: master -> variant -> newest segment (+ its AES key) must all answer 200.
    ponytail: a shallow master check passes geo-locked channels (their master is public, the segments/keys 403/404)."""
    import urllib.parse
    try:
        for _ in range(2):  # master -> variant (or variant -> itself)
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as r:
                url, body = r.geturl(), r.read().decode("utf-8", errors="ignore")
            if not body.startswith("#EXTM3U"):
                return False
            uris = [l for l in body.splitlines() if l and not l.startswith("#")]
            if "#EXT-X-STREAM-INF" not in body:
                break
            url = urllib.parse.urljoin(url, uris[0])
        if not uris:
            return False
        keys = re.findall(r'#EXT-X-KEY:.*?URI="([^"]+)"', body)
        for u in ([keys[-1]] if keys else []) + [uris[-1]]:
            req = urllib.request.Request(urllib.parse.urljoin(url, u), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as r:
                if not r.read(1024):
                    return False
        return True
    except Exception:
        return False


def fetch_au():
    with ThreadPoolExecutor(max_workers=6) as pool:
        ok = list(pool.map(lambda c: _au_alive(c[2]) or _au_alive(c[2]), AU_CHANNELS))  # one retry: ad pods / slow CDNs fail now and then
    dead = [c[0] for c, alive in zip(AU_CHANNELS, ok) if not alive]
    if dead:
        print(f"Australia: dropped dead/geo-locked — {', '.join(dead)}", flush=True)
    return [(f'#EXTINF:-1 tvg-id="{tid}" tvg-logo="{logo}" group-title="{AU_GROUP}",{name}', stream)
            for (name, logo, stream, tid), alive in zip(AU_CHANNELS, ok) if alive]


def uk_de_epg_tree():
    """Only the UK/DE channels we list, out of epgshare01 UK1 + DE1 (several MB each)."""
    ids = set(UK_EPG_ID.values()) | {re.search(r'tvg-id="([^"]*)"', x).group(1) for x, _ in DE_CHANNELS} - {""}
    root = ET.Element("tv")
    for url in UK_EPG:
        try:
            tree = ET.fromstring(gzip.decompress(fetch(url)).decode("utf-8", errors="ignore"))
        except Exception as e:
            print(f"UK/DE EPG failed {url}: {e}", flush=True); continue
        for el in tree:
            if el.get("id" if el.tag == "channel" else "channel") in ids:
                root.append(el)
    return root


def au_epg_tree(ids):
    """Only the guide of the Australian channels we list (the full AU guide is several MB)."""
    root = ET.Element("tv")
    try:
        tree = ET.fromstring(gzip.decompress(fetch(AU_EPG)).decode("utf-8", errors="ignore"))
    except Exception as e:
        print(f"AU EPG failed: {e}", flush=True)
        return root
    for el in tree:
        if el.get("id" if el.tag == "channel" else "channel") in ids:
            root.append(el)
    return root


# user request 2026-11-13: everything the IRIB hunt found (Sweden restream 185.9.2.18 = 47 channels, mostly Arabic; IRIB world
# service on live.presstv.co.uk (US); adabmedia.com (Tehran); other working hits from public m3u files) in one test folder.
TEST_GROUP = "سوید تست"
SWEDEN_TEST = [  # (name, stream)
    ("Sweden 1", "http://185.9.2.18/chid_1/index.m3u8"),
    ("Sweden 27", "http://185.9.2.18/chid_27/index.m3u8"),
    ("Sweden 144 - Al Sharqiya HD", "http://185.9.2.18/chid_144/index.m3u8"),
    ("Sweden 146 - Al Arabiya", "http://185.9.2.18/chid_146/index.m3u8"),
    ("Sweden 205", "http://185.9.2.18/chid_205/index.m3u8"),
    ("Sweden 218", "http://185.9.2.18/chid_218/index.m3u8"),
    ("Sweden 247", "http://185.9.2.18/chid_247/index.m3u8"),
    ("Sweden 282", "http://185.9.2.18/chid_282/index.m3u8"),
    ("Sweden 283", "http://185.9.2.18/chid_283/index.m3u8"),
    ("Sweden 285", "http://185.9.2.18/chid_285/index.m3u8"),
    ("Sweden 286", "http://185.9.2.18/chid_286/index.m3u8"),
    ("Sweden 288", "http://185.9.2.18/chid_288/index.m3u8"),
    ("Sweden 290", "http://185.9.2.18/chid_290/index.m3u8"),
    ("Sweden 299", "http://185.9.2.18/chid_299/index.m3u8"),
    ("Sweden 312", "http://185.9.2.18/chid_312/index.m3u8"),
    ("Sweden 327 - LBC", "http://185.9.2.18/chid_327/index.m3u8"),
    ("Sweden 347", "http://185.9.2.18/chid_347/index.m3u8"),
    ("Sweden 352", "http://185.9.2.18/chid_352/index.m3u8"),
    ("Sweden 367", "http://185.9.2.18/chid_367/index.m3u8"),
    ("Sweden 372", "http://185.9.2.18/chid_372/index.m3u8"),
    ("Sweden 374 - MBC 1", "http://185.9.2.18/chid_374/index.m3u8"),
    ("Sweden 375 - MBC 2", "http://185.9.2.18/chid_375/index.m3u8"),
    ("Sweden 376 - MBC 3", "http://185.9.2.18/chid_376/index.m3u8"),
    ("Sweden 377 - MBC 4", "http://185.9.2.18/chid_377/index.m3u8"),
    ("Sweden 378", "http://185.9.2.18/chid_378/index.m3u8"),
    ("Sweden 379", "http://185.9.2.18/chid_379/index.m3u8"),
    ("Sweden 382", "http://185.9.2.18/chid_382/index.m3u8"),
    ("Sweden 387", "http://185.9.2.18/chid_387/index.m3u8"),
    ("Sweden 391 - Al Jadeed", "http://185.9.2.18/chid_391/index.m3u8"),
    ("Sweden 423", "http://185.9.2.18/chid_423/index.m3u8"),
    ("Sweden 455", "http://185.9.2.18/chid_455/index.m3u8"),
    ("Sweden 516", "http://185.9.2.18/chid_516/index.m3u8"),
    ("Sweden 521", "http://185.9.2.18/chid_521/index.m3u8"),
    ("Sweden 597", "http://185.9.2.18/chid_597/index.m3u8"),
    ("Sweden 615", "http://185.9.2.18/chid_615/index.m3u8"),
    ("Sweden 616 - ON E", "http://185.9.2.18/chid_616/index.m3u8"),
    ("Sweden 659 - Al Hayat", "http://185.9.2.18/chid_659/index.m3u8"),
    ("Sweden 680", "http://185.9.2.18/chid_680/index.m3u8"),
    ("Sweden 706", "http://185.9.2.18/chid_706/index.m3u8"),
    ("Sweden 741", "http://185.9.2.18/chid_741/index.m3u8"),
    ("Sweden 742", "http://185.9.2.18/chid_742/index.m3u8"),
    ("Sweden 743", "http://185.9.2.18/chid_743/index.m3u8"),
    ("Sweden 845", "http://185.9.2.18/chid_845/index.m3u8"),
    ("Sweden 926 - IRINN (شبکه خبر)", "http://185.9.2.18/chid_926/index.m3u8"),
    ("Sweden 1126", "http://185.9.2.18/chid_1126/index.m3u8"),
    ("Sweden 1235", "http://185.9.2.18/chid_1235/index.m3u8"),
    ("Sweden 1289 - Al Nahar", "http://185.9.2.18/chid_1289/index.m3u8"),
    ("iFilm Persian (presstv.co.uk)", "https://live.presstv.co.uk/hls/ifilmfa_4_482/index.m3u8"),
    ("iFilm 2 (presstv.co.uk)", "https://live.presstv.co.uk/hls/ifilm2_4_482/index.m3u8"),
    ("iFilm Arabic (presstv.co.uk)", "https://live.presstv.co.uk/hls/ifilmar_4_482/index.m3u8"),
    ("iFilm English (presstv.co.uk)", "https://live.presstv.co.uk/hls/ifilmen_4_482/index.m3u8"),
    ("Press TV (presstv.co.uk)", "https://live.presstv.co.uk/hls/presstv_4_482/index.m3u8"),
    ("Hispan TV (presstv.co.uk)", "https://live.presstv.co.uk/hls/hispantv_4_482/index.m3u8"),
    ("شبکه ورزش (adabmedia)", "https://cp11.adabmedia.com/hls2/varzeshtest.m3u8"),
    ("شبکه سه (adabmedia)", "https://cp11.adabmedia.com/hls2/tv3test.m3u8"),
    ("شبکه سه پشتیبان (adabmedia)", "https://cp11.adabmedia.com/hls2/tv3.m3u8"),
    ("Persiana Sports (adabmedia)", "https://cp11.adabmedia.com/hls2/persiana.m3u8"),
    ("beIN Sports 1 (adabmedia)", "https://cp11.adabmedia.com/hls2/bein1.m3u8"),
    ("Mahua Khabar (1080p) (cdn.ottlive.co.in)", "https://cdn.ottlive.co.in/mahuakhabar/index.m3u8"),
    ("Khabar Fast (576p) (d2gvyg6lvauoko.cloudfront.net)", "https://d2gvyg6lvauoko.cloudfront.net/230226/khabarfast/playlist.m3u8?hdnts=st=1735898689~exp=1835898688~acl=*~hmac=f5fe24724fe05481e3841f9eb5ab8efdee0a3dd83645ae9dcf45703f525bab7b"),
    ("Pratham Khabar 24x7 (576p) (livelegitpro.in)", "https://livelegitpro.in/hls2/newstime/index.m3u8"),
    ("Har Khabar (576p) (samitaorigin.tangotv.in)", "https://samitaorigin.tangotv.in/HARKHABAR/SAMITAORIGIN/index.m3u8"),
    ("Hindi Khabar (1080p) (stream.ottlive.co.in)", "https://stream.ottlive.co.in/hindikhabar/index.m3u8"),
    ("Aaj Ki Khabar (1080p) (vglivessai.akamaized.net)", "https://vglivessai.akamaized.net/sg/v1/master/611d79b11b77e2f571934fd80ca1413453772ac7/a65577ae-f9df-4ba8-bcb5-bcd1f04d06cb/index.m3u8"),
    ("پرشیانا مستند (scihls.persiana.live)", "https://scihls.persiana.live/hls/stream.m3u8"),
    ("امید جاودان (livestream.5centscdn.com)", "https://livestream.5centscdn.com/pwocchurchweb1/cebac1e921182acff008ab1222f0c916.sdp/playlist.m3u8"),
    ("Omid e Iran TV (oitnhls.wns.live)", "https://oitnhls.wns.live/hls/stream.m3u8"),
    ("Holy Quran 106.1 (185.105.4.106)", "http://185.105.4.106:1935/live/radio-106-1/playlist.m3u8"),
    ("QURAN TV ksa (46.245.160.224)", "http://46.245.160.224/mekke/mekke/chunklist_w581447799.m3u8"),
    ("Quran tv (46.245.160.224)", "http://46.245.160.224/mekke/mekke/gmswf.m3u8"),
    ("BAHRAIN QURAN (5c7b683162943.streamlock.net)", "https://5c7b683162943.streamlock.net/live/ngrp:bahrainquran_all/playlist.m3u8"),
    ("Bahrain Quran(480p) (5c7b683162943.streamlock.net)", "https://5c7b683162943.streamlock.net:443/live/ngrp:bahrainquran_all/chunklist_w1461721754_b978000.m3u8"),
    ("QURAN (cdn-globecast.akamaized.net)", "https://cdn-globecast.akamaized.net/live/eds/saudi_quran/hls_roku/index.m3u8"),
    ("The Holy Quran  by Sheikh Mahmoud Al-Hus (jazzgroove.org)", "https://jazzgroove.org/jazzgroove-mix-2.m3u"),
    ("Alquran (1080p) (ktvlive.online)", "https://ktvlive.online/stream/hls/ch1.m3u8"),
    ("SHARJAH QURAN (live.kwikmotion.com)", "https://live.kwikmotion.com/sharjahtvquranlive/shqurantv.smil/playlist.m3u8"),
    ("Holy Quran Radio (1080p) (live.kwikmotion.com)", "https://live.kwikmotion.com/sbrksaquranradiolive/srpksaquranradio/playlist.m3u8"),
    ("Sharjah Radio Quran (1080p) (live.kwikmotion.com)", "https://live.kwikmotion.com/smcquranlive/quranradiolive/playlist.m3u8"),
    ("QURAN (m.live.net.sa)", "http://m.live.net.sa:1935/live/quran/playlist.m3u8"),
    ("Al Quran Al Kareem TV (720p) (m.live.net.sa)", "http://m.live.net.sa:1935/live/quran/gmswf.m3u8"),
    ("Saudi Quran Live (m.live.net.sa)", "http://m.live.net.sa:1935/live/quran/quran.m3u8"),
    ("MMN HD Quran (mmn.mypsx.net)", "http://mmn.mypsx.net:1935/live/mmnhdquran/playlist.m3u8"),
    ("Quran Program Oman   إذاعة-القرآن-الكريم (partwota.cdn.mgmlcdn.com)", "https://partwota.cdn.mgmlcdn.com/quranrdoorg/quranrdo.stream_aac/chunklist.m3u8"),
    ("Iqraa Quran (1080p) (playlist.fasttvcdn.com)", "https://playlist.fasttvcdn.com/pl/dlkqw1ftuvuuzkcb4pxdcg/Iqraafasttv2/playlist.m3u8"),
    ("Qatar Television The Holy Quran (qatartv.akamaized.net)", "https://qatartv.akamaized.net/hls/live/20000612/qtvquran/master1080p.m3u8"),
    ("Qatar TV The Holy Quran (1080p) (qatartv.akamaized.net)", "https://qatartv.akamaized.net/hls/live/20000612/qtvquran/master.m3u8"),
    ("RadyoHome - Kur’an Arapça (Quran Arabic) (ssl4.radyotvonline.com)", "https://ssl4.radyotvonline.com/radyohome/kuranarapca.stream_aac/chunklist_w1487243334.m3u8"),
    ("Holy Quran Radio Nablus (720p) (streaming.zaytonatube.com)", "http://streaming.zaytonatube.com:8080/holyquran/holyquran/video.m3u8"),
    ("Quran (vodzong.mjunoon.tv)", "https://vodzong.mjunoon.tv:8087/streamtest/SaudiQuran-142/playlist.m3u8"),
]


# user request 2026-11-13: the 79.127.207.193 restream (Zurich; Arena/Art/SuperSport/KSport/Tring/Eurosport/ORF/HRT, from
# KaneenApp/NeuroSources) -- server was down when added, kept WITHOUT an alive check so the owner can see/try them.
ARENA_TEST = [  # (name, stream)
    ("Arena Premium 1 HD", "http://79.127.207.193:80/ArenaPremium1HD/playlist.m3u8"),
    ("Arena Premium 2 HD", "http://79.127.207.193:80/ArenaPremium2HD/playlist.m3u8"),
    ("Arena Premium 3 HD", "http://79.127.207.193:80/ArenaPremium3HD/playlist.m3u8"),
    ("Arena Sport 1 HD", "http://79.127.207.193:80/ArenaSport1HD/playlist.m3u8"),
    ("Arena Sport 2 HD", "http://79.127.207.193:80/ArenaSport2HD/playlist.m3u8"),
    ("Arena Sport 3 HD", "http://79.127.207.193:80/ArenaSport3HD/playlist.m3u8"),
    ("Arena Sport 4 HD", "http://79.127.207.193:80/ArenaSport4HD/playlist.m3u8"),
    ("Arena Sport 5 HD", "http://79.127.207.193:80/ArenaSport5HD/playlist.m3u8"),
    ("Arena Sport 6 HD", "http://79.127.207.193:80/ArenaSport6HD/playlist.m3u8"),
    ("Arena Sport 7 HD", "http://79.127.207.193:80/ArenaSport7HD/playlist.m3u8"),
    ("Arena Sport 8 HD", "http://79.127.207.193:80/ArenaSport8HD/playlist.m3u8"),
    ("Arena Sport 9 HD", "http://79.127.207.193:80/ArenaSport9HD/playlist.m3u8"),
    ("Arena Sport 10 HD", "http://79.127.207.193:80/ArenaSport10HD/playlist.m3u8"),
    ("Super Sport 1", "http://79.127.207.193:80/Supersport1/playlist.m3u8"),
    ("Super Sport 2", "http://79.127.207.193:80/Supersport2/playlist.m3u8"),
    ("Super Sport 3", "http://79.127.207.193:80/Supersport3/playlist.m3u8"),
    ("Super Sport 4", "http://79.127.207.193:80/Supersport4/playlist.m3u8"),
    ("Super Sport 5", "http://79.127.207.193:80/Supersport5/playlist.m3u8"),
    ("Super Sport 6", "http://79.127.207.193:80/Supersport6/playlist.m3u8"),
    ("Super Sport 7", "http://79.127.207.193:80/Supersport7/playlist.m3u8"),
    ("Super Sport 2", "http://79.127.207.193/Supersport2/playlist.m3u8"),
    ("Super Sport 3", "http://79.127.207.193/Supersport3/playlist.m3u8"),
    ("Super Sport 4", "http://79.127.207.193/Supersport4/playlist.m3u8"),
    ("Super Sport 5", "http://79.127.207.193/Supersport5/playlist.m3u8"),
    ("Super Sport 6", "http://79.127.207.193/Supersport6/playlist.m3u8"),
    ("Tring Sport 1", "http://79.127.207.193:80/TringSport1HD/playlist.m3u8"),
    ("Tring Sport 2", "http://79.127.207.193:80/TringSport2HD/playlist.m3u8"),
    ("KSport 1 HD", "http://79.127.207.193:80/KSport1/playlist.m3u8"),
    ("KSport 2 HD", "http://79.127.207.193:80/KSport2/playlist.m3u8"),
    ("KSport 3 HD", "http://79.127.207.193:80/KSport3/playlist.m3u8"),
    ("KSport 4 HD", "http://79.127.207.193:80/KSport4/playlist.m3u8"),
    ("Art Sport 1 HD", "http://79.127.207.193:80/ArtSport1HD/playlist.m3u8"),
    ("Art Sport 2 HD", "http://79.127.207.193:80/ArtSport2/playlist.m3u8"),
    ("Art Sport 3 HD", "http://79.127.207.193:80/ArtSport3/playlist.m3u8"),
    ("Art Sport 4 HD", "http://79.127.207.193:80/ArtSport4/playlist.m3u8"),
    ("Art Sport 5 HD", "http://79.127.207.193:80/ArtSport5/playlist.m3u8"),
    ("Art Sport 6 HD", "http://79.127.207.193:80/ArtSport6/playlist.m3u8"),
    ("Eurosport 1 HD", "http://79.127.207.193:80/Eurosport1HD/playlist.m3u8"),
    ("Eurosport 2 HD", "http://79.127.207.193:80/Eurosport2HD/playlist.m3u8"),
    ("ORF 2", "http://79.127.207.193/ORF2/playlist.m3u8"),
    ("HRT International", "http://79.127.207.193/HRTint/playlist.m3u8"),
    ("RK TV (adult)", "http://79.127.207.193:80/RealityKings/playlist.m3u8"),
]


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def extract(text, group=None):
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("#EXTINF"):
            if group is None:
                pass  # ponytail: group=None keeps each entry's own group-title (e.g. per-category VOD source)
            elif GROUP_RE.search(line):
                line = GROUP_RE.sub(f'group-title="{group}"', line)
            else:
                line = line.replace("#EXTINF:-1", f'#EXTINF:-1 group-title="{group}"', 1)
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or
                  lines[j].strip().startswith("#EXT") and not lines[j].strip().startswith("#EXTINF")):
                j += 1
            if j < len(lines) and not lines[j].strip().startswith("#"):
                yield line, lines[j].strip()
                i = j + 1; continue
        i += 1


def telewebion_epg_tree():
    """Real Telewebion programme titles (also for "شبکه یک") from Telewebion's own anonymous API; tvg-id and channel slug come
    from the تلوبیون source playlist. Replaces the file the owner's server used to publish. Returns an <tv> element (empty on failure)."""
    import datetime, json, urllib.parse, urllib.request
    from concurrent.futures import ThreadPoolExecutor
    root = ET.Element("tv")
    try:
        lines = fetch("https://raw.githubusercontent.com/Samhouston010/sepehr-irib-epg/main/sepehr.m3u").decode("utf-8", errors="ignore").split(chr(10))
        chmap = {}
        for i, ln in enumerate(lines):
            if ln.startswith("#EXTINF"):
                tid = re.search(r'tvg-id="([^"]+)"', ln)
                for nxt in lines[i + 1:i + 6]:
                    m = re.search(r"telewebion\.(?:ir|net)/([a-z0-9_]+)/live/", nxt)
                    if m:
                        if tid:
                            chmap[tid.group(1)] = m.group(1)
                        break
        now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        d1, d2 = (now - datetime.timedelta(days=2)).date(), (now + datetime.timedelta(days=1)).date()
        hdr = {"User-Agent": "Telewebion-AndroidTV-2.3.5(135)-TELEWEBION_TV-_release", "X-APP-VERSION": "135", "X-OS": "AndroidTV"}

        def one(item):
            tid, slug = item
            q = urllib.parse.urlencode({"ChannelDescriptor": slug, "IsClip": "false", "FromDate": d1, "ToDate": d2, "First": 300, "Offset": 0})
            try:
                req = urllib.request.Request("https://gateway.telewebion.net/kandoo/channel/getChannelEpisodesByDate/?" + q, headers=hdr)
                return tid, json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))["body"]["queryChannel"][0]["episodes"]
            except Exception:  # noqa: BLE001
                return tid, []
        with ThreadPoolExecutor(8) as ex:
            results = list(ex.map(one, chmap.items()))
        n = 0
        for tid, eps in results:
            for e in sorted(eps, key=lambda e: e["started_at"]):
                try:
                    a = datetime.datetime.strptime(e["started_at"][:19], "%Y-%m-%dT%H:%M:%S")
                    z = datetime.datetime.strptime(e["ended_at"][:19], "%Y-%m-%dT%H:%M:%S")
                except Exception:  # noqa: BLE001
                    continue
                p = e.get("program") or {}
                title = (p.get("title") or "").strip() or (e.get("title") or "").strip()
                sub = (e.get("title") or "").strip()
                if not title or z <= a:
                    continue
                pr = ET.SubElement(root, "programme", start=a.strftime("%Y%m%d%H%M%S") + " +0000", stop=z.strftime("%Y%m%d%H%M%S") + " +0000", channel=tid)
                ET.SubElement(pr, "title", lang="fa").text = title
                if sub and sub != title:
                    ET.SubElement(pr, "sub-title", lang="fa").text = sub
                n += 1
        print(f"Telewebion EPG (public API): {len(chmap)} channels, {n} programmes", flush=True)
    except Exception as ex:  # noqa: BLE001
        print("Telewebion EPG skipped:", ex, flush=True)
    return root


_TW_VOD_MAIN = ("tv1", "tv2", "tv3", "tv4", "tehran", "irinn", "ifilm", "jahanbin")   # channels that get VOD catch-up rows
_TW_VOD_MARK = "تلوبیون Catch-up VOD"
_TW_VOD_PER_CHANNEL = 40


def telewebion_catchup_rows(tele_rows):
    """tele_rows: [(extinf, slug)] of the Telewebion live channels. -> list of (extinf, url): the recent, already-aired programmes of
    each main channel as individual playable entries (group "تلوبیون Catch-up VOD: <channel>"), through the Cloudflare Worker's archive route.
    Programme list comes from Telewebion's own anonymous API at build time."""
    import datetime, json, urllib.parse, urllib.request
    from concurrent.futures import ThreadPoolExecutor
    if not _TW_WORKER:
        return []
    names = {}
    for ex, slug in tele_rows:
        if slug in _TW_VOD_MAIN and slug not in names:
            nm = ex.rsplit(",", 1)[-1].strip()
            lg = re.search(r'tvg-logo="([^"]*)"', ex)
            names[slug] = (nm, lg.group(1) if lg else "")
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    d1, d2 = (now - datetime.timedelta(days=2)).date(), (now + datetime.timedelta(days=1)).date()
    hdr = {"User-Agent": "Telewebion-AndroidTV-2.3.5(135)-TELEWEBION_TV-_release", "X-APP-VERSION": "135", "X-OS": "AndroidTV"}

    def one(slug):
        q = urllib.parse.urlencode({"ChannelDescriptor": slug, "IsClip": "false", "FromDate": d1, "ToDate": d2, "First": 300, "Offset": 0})
        try:
            req = urllib.request.Request("https://gateway.telewebion.net/kandoo/channel/getChannelEpisodesByDate/?" + q, headers=hdr)
            return slug, json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))["body"]["queryChannel"][0]["episodes"]
        except Exception:  # noqa: BLE001
            return slug, []
    rows = []
    tz = datetime.timedelta(hours=3, minutes=30)
    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(one, [s for s in _TW_VOD_MAIN if s in names]))
    for slug, eps in results:
        n = 0
        for e in sorted(eps, key=lambda e: e["started_at"], reverse=True):
            try:
                a = datetime.datetime.strptime(e["started_at"][:19], "%Y-%m-%dT%H:%M:%S")
                z = datetime.datetime.strptime(e["ended_at"][:19], "%Y-%m-%dT%H:%M:%S")
            except Exception:  # noqa: BLE001
                continue
            if z > now or (z - a).total_seconds() < 120 or n >= _TW_VOD_PER_CHANNEL:   # only programmes that have finished airing
                continue
            p = e.get("program") or {}
            title = ((p.get("title") or "").strip() or (e.get("title") or "").strip()).replace(",", "،").replace('"', "'")
            sub = (e.get("title") or "").strip().replace(",", "،").replace('"', "'")
            if not title:
                continue
            n += 1
            img = ("https://static.telewebion.net/episodeImages/%s/default" % e["image"]) if e.get("image") else names[slug][1]
            rows.append(('#EXTINF:-1 tvg-logo="%s" group-title="%s: %s",%s%s \u2022 %s' % (
                img, _TW_VOD_MARK, names[slug][0], title, (" - " + sub) if sub and sub != title else "", (a + tz).strftime("%m/%d %H:%M")),
                "%s/tw/a/%s/%s/master.m3u8" % (_TW_WORKER, slug, e["EpisodeID"])))
    print(f"Telewebion catch-up VOD rows: {len(rows)}", flush=True)
    return rows


def build_epg(extra_trees=()):
    root = ET.Element("tv")
    seen = set()
    for url in EPG_SOURCES:
        data = fetch(url)
        if url.endswith(".gz"):
            data = gzip.decompress(data)
        tree = ET.fromstring(data.decode("utf-8", errors="ignore"))
        for ch in tree.findall("channel"):
            cid = ch.get("id", "")
            if cid not in seen:
                root.append(ch); seen.add(cid)
        for prog in tree.findall("programme"):
            root.append(prog)
    for tree in extra_trees:
        for ch in tree.findall("channel"):
            cid = ch.get("id", "")
            if cid not in seen:
                root.append(ch); seen.add(cid)
        for prog in tree.findall("programme"):
            root.append(prog)
    xml = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode").encode("utf-8")
    with gzip.open("epg.xml.gz", "wb", compresslevel=9) as f:
        f.write(xml)
    print(f"EPG: {len(seen)} channels", flush=True)


def main():
    aparat, aparat_epg = [], None  # ponytail: temporarily disabled by user request 2026-07-11 -- too crowded
    print("Aparat VOD: disabled", flush=True)
    arte, arte_epg = [], None  # ponytail: temporarily disabled by user request 2026-07-11
    print("ARTE VOD: disabled", flush=True)
    build_epg(extra_trees=[telewebion_epg_tree(), au_epg_tree({c[3] for c in AU_CHANNELS}), uk_de_epg_tree()])
    cat_by_id, logo_by_id = load_iptvorg_meta()
    logo_by_id.update(MANUAL_LOGO_OVERRIDES)
    print(f"iptv-org meta: {len(cat_by_id)} channels, {len(logo_by_id)} logos", flush=True)
    epg_url = "https://raw.githubusercontent.com/Samhouston010/persian-tv/master/epg.xml.gz"
    out = [f'#EXTM3U url-tvg="{epg_url}"', ""]
    # channels the owner wants at the very top (top_channels.m3u: #EXTINF line, then its URL)
    try:
        _t = open("top_channels.m3u", encoding="utf-8").read().splitlines()
        for _i, _l in enumerate(_t[:-1]):
            if _l.startswith("#EXTINF") and _t[_i + 1].startswith("http"):
                out.append(_l); out.append(_t[_i + 1]); out.append("")
    except FileNotFoundError:
        pass
    total = 0
    _tw_direct_rows = []
    _tw_live_rows = []
    for group, url in SOURCES:
        text = fetch(url).decode("utf-8", errors="ignore")
        entries = list(extract(text, group))
        # ponytail: Sepehr VOD "سریال" category disabled by user request 2026-07-11 -- too crowded
        entries = [e for e in entries if 'سپهر VOD - سریال' not in e[0]]
        for extinf, stream in entries:
            extinf = _patch_tele_logo(extinf, stream)
            extinf = _fill_logo(extinf, logo_by_id)
            extinf = _wide_persiana_logo(extinf)
            # 2026-10-01, final call: owner wants the direct feed for good. Segments (the actual video
            # bytes) were never proxied either way -- only the playlist text was -- so this toggle alone
            # was never going to fix the remaining stutter; it's Telewebion's own edge throughput to him
            # that night (~50KB/s on one segment, confirmed via logcat), external, not fixable here.
            # 2026-10-01: go straight to the .net host. ncdn.telewebion.ir 301s there anyway (one wasted hop) and its
            # TLS certificate is REVOKED (Windows/schannel players refuse it); .net works everywhere. After the logo
            # patch on purpose -- _TELE_SLUG_RE keys on "telewebion.ir".
            stream = stream.replace("https://ncdn.telewebion.ir/", "https://ncdn.telewebion.net/")
            # 2026-10-01: live channels via the owner's free Cloudflare Worker relay (trimmed playlist + cached segments,
            # source: Desktop\Telewebion_Fix\worker\worker.js). Free plan = 100k requests/day (~27 viewer-hours/day for
            # everyone together); set TW_WORKER="" in the build environment to fall back to the direct .net links.
            direct_stream = stream
            if _TW_WORKER:
                stream = re.sub(r"https://ncdn\.telewebion\.net/([a-z0-9_]+)/live/playlist\.m3u8",
                                _TW_WORKER + r"/tw/\1/master.m3u8", stream)
            af = _AF_TELE if "telewebion" in stream else _AF_NORMAL
            out.append(extinf); out.append(af); out.append(stream); out.append("")
            _m_tw = re.search(r"/tw/([a-z0-9_]+)/master[.]m3u8", stream)
            if _m_tw and _TW_WORKER and stream.startswith(_TW_WORKER):
                _tw_live_rows.append((extinf, _m_tw.group(1)))
            if stream != direct_stream:   # escape hatch: same channel, plain direct link, in its own group (Worker quota can run out)
                _tw_direct_rows.append((re.sub(r'group-title="[^"]*"', 'group-title="📡 تلوبیون (مستقیم)"', extinf), direct_stream))
        # English Club only in تلوبیون group (once)
        ec_count = 0
        if group and "تلوبیون" in group:
            for name, stream in _EC_CHANNELS:
                extinf = f'#EXTINF:-1 group-title="{group}" tvg-logo="{_EC_LOGO}",{name}'
                out.append(extinf); out.append(_AF_EC); out.append(stream); out.append("")
            ec_count = len(_EC_CHANNELS)
        if group and "پرشیانا" in group:
            mbc_extinf = '#EXTINF:-1 tvg-id="" tvg-name="MBC Persia" tvg-logo="https://upload.wikimedia.org/wikipedia/commons/8/8f/MBC_Persia_Logo.png" group-title="%s",MBC Persia' % group
            out.append(mbc_extinf); out.append(_AF_NORMAL); out.append("https://shd-gcp-live.edgenextcdn.net/live/bitmovin-mbc-persia/818ee8e4b592dc497608f066d825bfb4/index.m3u8"); out.append("")
            mbc_backup_extinf = '#EXTINF:-1 tvg-id="" tvg-name="MBC Persia (بکاپ)" tvg-logo="https://upload.wikimedia.org/wikipedia/commons/8/8f/MBC_Persia_Logo.png" group-title="%s",MBC Persia (بکاپ)' % group
            out.append(mbc_backup_extinf); out.append(_AF_NORMAL); out.append("https://hls.mbcpersia.live/hls/stream.m3u8"); out.append("")
            ec_count += 2
            for tvg_id, name, stream in _PERSIANA_EXTRA:
                extinf = _fill_logo(f'#EXTINF:-1 tvg-id="{tvg_id}" group-title="{group}",{name}', logo_by_id)
                out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
            ec_count += len(_PERSIANA_EXTRA)
        total += len(entries) + ec_count
        label = f" (+{ec_count} extra)" if ec_count else ""
        print(f"{group or url}: {len(entries)} channels{label}", flush=True)
    for _x, _s in telewebion_catchup_rows(_tw_live_rows):      # VOD catch-up: recent programmes of the main channels
        out.append(_x); out.append(_AF_TELE); out.append(_s); out.append("")
        total += 1
    for _x, _s in _tw_direct_rows:        # the escape-hatch group of plain direct Telewebion links (see above)
        out.append(_x); out.append(_AF_TELE); out.append(_s); out.append("")
    total += len(_tw_direct_rows)
    # سیمای آزادی right under Iran International (first 2 entries), not appended at the end
    _keep = [e for e in NEWS_CHANNELS[2:] if "Salem News" in e[0] or "Daily Wire" in e[0]]
    news = _alive(NEWS_CHANNELS[:2], "News") + load_simay_live() + _alive([e for e in NEWS_CHANNELS[2:] if e not in _keep], "News") + _keep
    for extinf, stream in news:
        extinf = _fill_logo(extinf, logo_by_id)
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(news)
    print(f"News: {len(news)} channels", flush=True)
    uk = _alive(UK_CHANNELS, "UK")
    for extinf, stream in uk:
        out.append(extinf); out.append(_uk_props(stream)); out.append(stream); out.append("")
    total += len(uk)
    print(f"UK: {len(uk)} channels", flush=True)
    de = _alive(DE_CHANNELS, "DE")
    for extinf, stream in de:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(de)
    print(f"DE: {len(de)} channels", flush=True)
    # 2026-10-01: crime / prison / court TV group (same list the owner's own server serves). Not liveness-filtered here:
    # the Samsung/Roku (jmp2.uk) links answer differently to GitHub's runner IPs than to real devices.
    for _n, _lg, _u in CRIME_CHANNELS:
        out.append('#EXTINF:-1 group-title="🚔 جنایی و زندان" tvg-logo="%s",%s' % (_lg, _n))
        out.append(_AF_NORMAL); out.append(_u); out.append("")
    total += len(CRIME_CHANNELS)
    print(f"Crime: {len(CRIME_CHANNELS)} channels", flush=True)
    # 2026-10-02: MBC channels that ship WITHOUT DRM on MBC's own CDN (public HLS, 1080p, open from the US). MBC 2 / MBC Max are
    # DRM-locked (clearkey) and are NOT included. Group «MBC HD» is a plain group, no liveness filter (the CDN answers GitHub runners too).
    for _n, _lg, _u in MBC_HD_CHANNELS:
        out.append('#EXTINF:-1 tvg-id="" tvg-name="%s" tvg-logo="%s" group-title="MBC HD",%s' % (_n, _lg, _n))
        out.append(_AF_NORMAL); out.append(_u); out.append("")
    total += len(MBC_HD_CHANNELS)
    print(f"MBC HD: {len(MBC_HD_CHANNELS)} channels", flush=True)
    for _n, _lg, _u in ARABIC_CHANNELS:
        out.append('#EXTINF:-1 tvg-id="" tvg-name="%s" tvg-logo="%s" group-title="📺 عربی",%s' % (_n, _lg, _n))
        out.append(_AF_NORMAL); out.append(_u); out.append("")
    total += len(ARABIC_CHANNELS)
    for _n, _lg, _u in TAJIKISTAN_CHANNELS:
        out.append('#EXTINF:-1 tvg-id="" tvg-name="%s" tvg-logo="%s" group-title="تاجیکستان",%s' % (_n, _lg, _n))
        out.append(_AF_NORMAL); out.append(_u); out.append("")
    total += len(TAJIKISTAN_CHANNELS)
    print(f"Tajikistan: {len(TAJIKISTAN_CHANNELS)} channels", flush=True)
    for _n, _lg, _u in UZBEKISTAN_CHANNELS:
        out.append('#EXTINF:-1 tvg-id="" tvg-name="%s" tvg-logo="%s" group-title="ازبکستان",%s' % (_n, _lg, _n))
        out.append(_AF_NORMAL); out.append(_u); out.append("")
    total += len(UZBEKISTAN_CHANNELS)
    print(f"Uzbekistan: {len(UZBEKISTAN_CHANNELS)} channels", flush=True)
    for _n, _lg, _u in KAZAKHSTAN_CHANNELS:
        out.append('#EXTINF:-1 tvg-id="" tvg-name="%s" tvg-logo="%s" group-title="قزاقستان",%s' % (_n, _lg, _n))
        out.append(_AF_NORMAL); out.append(_u); out.append("")
    total += len(KAZAKHSTAN_CHANNELS)
    print(f"Kazakhstan: {len(KAZAKHSTAN_CHANNELS)} channels", flush=True)
    for _n, _lg, _u in MONGOLIA_CHANNELS:
        out.append('#EXTINF:-1 tvg-id="" tvg-name="%s" tvg-logo="%s" group-title="مغولستان",%s' % (_n, _lg, _n))
        out.append(_AF_NORMAL); out.append(_u); out.append("")
    total += len(MONGOLIA_CHANNELS)
    print(f"Mongolia: {len(MONGOLIA_CHANNELS)} channels", flush=True)
    houston = []  # ponytail: temporarily disabled by user request 2026-07-11 -- too crowded
    print("Houston: disabled", flush=True)
    music = _alive(MUSIC_CHANNELS, "Music")
    for extinf, stream in music:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(music)
    print(f"Music: {len(music)} channels", flush=True)
    movies = []  # ponytail: temporarily disabled by user request 2026-07-14
    print("Movie (parsatv.com): disabled", flush=True)
    # ponytail: geo-blocked — needs VPN (Saudi/Middle East) active on device to stream
    _ROT_REF = "#EXTVLCOPT:http-referrer=https://rotana.net/"
    # disabled by user request 2026-07-01 — geo-blocked, no non-VPN fix yet
    arabic_music = [
        # _mch("Rotana Music",  "https://upload.wikimedia.org/wikipedia/commons/0/00/Rotana_Music_Logo.png", "https://rotana.hibridcdn.net/rotananet/music_net-7Y83PP5adWixDF93/playlist.m3u8"),
        # _mch("Rotana Clip",   "https://upload.wikimedia.org/wikipedia/commons/1/18/Rotana_Clip_Logo.png",  "https://rotana.hibridcdn.net/rotananet/clip_net-7Y83PP5adWixDF93/playlist.m3u8"),
    ]
    for extinf, stream in arabic_music:
        out.append(extinf); out.append(_ROT_REF); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(arabic_music)
    print(f"Arabic Music: {len(arabic_music)} channels", flush=True)
    vod = fetch_iranintl_vod()  # re-enabled by user request 2026-09-05, appended at end of playlist
    # Fox 26 Houston VOD removed 2026-09-16 at the user's request (not wanted at all);
    # fetch_fox26_vod() is kept only in case it's ever asked for again. The live
    # Fox 26 Houston channel is unaffected.
    for extinf, stream in aparat:
        out.append(extinf); out.append(stream); out.append("")
    total += len(aparat)
    for extinf, stream in arte:
        out.append(extinf); out.append(stream); out.append("")
    total += len(arte)
    # ponytail: disabled 2026-07-11 -- confirmed dead. Every single title's mp4 URL now
    # serves the exact same 41,316,739-byte file (checked Boomerang/Enola Holmes 2/Mezon
    # Kaar/2 Rooz Dirtar), a generic notice clip telling viewers to watch on iranproud.com
    # directly. The site retired this CDN mirror; no working link exists here anymore.
    # namakade = fetch_namakade_vod()
    # for extinf, stream in namakade:
    #     out.append(extinf); out.append(stream); out.append("")
    # total += len(namakade)
    # print(f"Namakade (IranProud) VOD: {len(namakade)} videos", flush=True)
    ted = []  # ponytail: TED re-enabled 2026-09-05 then reverted same day -- 7259 talks across 340 groups ballooned the file to 3.1MB, user said keep it disabled for now
    israel = fetch_israel()
    for extinf, stream in israel:
        extinf = _fill_logo(extinf, logo_by_id)
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(israel)
    print(f"Israel: {len(israel)} channels", flush=True)
    roku_us = fetch_roku_us()
    for extinf, stream in roku_us:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(roku_us)
    print(f"Roku US News/Sports: {len(roku_us)} channels", flush=True)
    au = fetch_au()
    for extinf, stream in au:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(au)
    print(f"Australia: {len(au)} channels", flush=True)
    sweden = _alive([(f'#EXTINF:-1 group-title="{TEST_GROUP}",{name}', stream) for name, stream in SWEDEN_TEST], "Sweden test")
    for extinf, stream in sweden:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(sweden)
    print(f"Sweden test: {len(sweden)} channels", flush=True)
    for name, stream in ARENA_TEST:  # no alive check on purpose (see ARENA_TEST)
        out.append(f'#EXTINF:-1 group-title="{TEST_GROUP}",{name} (Arena server)'); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(ARENA_TEST)
    # user request 2026-07-12: new parsatv.com channels go at the top of ایران, iptv-org after
    parsatv_extra = [(f'#EXTINF:-1 tvg-logo="{logo}" group-title="ایران",{name}', stream)
                      for name, logo, stream in PARSATV_IRAN_EXTRA]
    for extinf, stream in parsatv_extra:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(parsatv_extra)
    print(f"Iran (parsatv.com): {len(parsatv_extra)} channels", flush=True)
    fas_extra = _alive([(f'#EXTINF:-1 tvg-logo="{logo}" group-title="ایران",{name}', stream)
                        for name, logo, stream in FAS_LANG_EXTRA], "Iran (Persian-language extra)")
    for extinf, stream in fas_extra:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(fas_extra)
    print(f"Iran (Persian-language extra): {len(fas_extra)} channels", flush=True)
    gem_tv = [(f'#EXTINF:-1 tvg-logo="{logo}" group-title="\U0001f48e جم تی‌وی",{name}', stream)
              for name, logo, stream in GEM_TV_CHANNELS]
    for extinf, stream in gem_tv:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(gem_tv)
    print(f"GEM TV: {len(gem_tv)} channels", flush=True)
    hd_extra = [(f'#EXTINF:-1 tvg-logo="{logo}" group-title="{grp}",{name}', stream) for grp, name, logo, stream in HD_EXTRA]
    for extinf, stream in hd_extra:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(hd_extra)
    print(f"HD extra: {len(hd_extra)} channels", flush=True)
    aburaihan_extra = [(f'#EXTINF:-1 tvg-id="{tvgid}" tvg-name="{name}" tvg-logo="{logo}" group-title="\U0001f4e1 تلوبیون ابوریحان",{name}', stream)
                       for tvgid, name, logo, stream in ABURAIHAN_EXTRA]
    for extinf, stream in aburaihan_extra:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(aburaihan_extra)
    print(f"Telewebion Aburaihan: {len(aburaihan_extra)} channels", flush=True)
    iran_org = fetch_iran_org(cat_by_id, logo_by_id)
    for extinf, stream in iran_org:
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(iran_org)
    print(f"Iran (iptv-org): {len(iran_org)} channels", flush=True)
    for extinf, stream in vod:
        out.append(extinf); out.append(stream); out.append("")
    total += len(vod)
    print(f"Iran Intl VOD: {len(vod)} videos", flush=True)
    for extinf, stream in ted:
        out.append(extinf); out.append(stream); out.append("")
    total += len(ted)
    sepehr_vod_text = fetch("https://raw.githubusercontent.com/Samhouston010/sepehr-irib-epg/main/sepehr_vod.m3u").decode("utf-8", errors="ignore")
    sepehr_vod = [e for e in extract(sepehr_vod_text, None) if 'سپهر VOD - سریال' not in e[0]]
    for extinf, stream in sepehr_vod:
        extinf = _fill_logo(extinf, logo_by_id)
        out.append(extinf); out.append(_AF_NORMAL); out.append(stream); out.append("")
    total += len(sepehr_vod)
    print(f"Sepehr VOD: {len(sepehr_vod)} videos", flush=True)
    os.makedirs("ایران", exist_ok=True)
    iran_file = ["#EXTM3U", ""]
    for extinf, stream in parsatv_extra + iran_org:
        iran_file.append(extinf); iran_file.append(_AF_NORMAL); iran_file.append(stream); iran_file.append("")
    with open("ایران/ایران.m3u", "w", encoding="utf-8") as f:
        f.write("\n".join(iran_file))
    # owner 2026-12-07: VOA Learning English's video archive (English in a Minute, News Words, English @ the
    # Movies, Everyday Grammar TV). VOA was defunded in April 2025 and the site is frozen, so this is a static
    # file in this repo (voa_vod.m3u) instead of a crawler that would re-fetch 576 dead-still pages every build.
    if os.path.exists("voa_vod.m3u"):
        voa = list(extract(open("voa_vod.m3u", encoding="utf-8").read(), "📚 VOA VOD"))
        for extinf, stream in voa:
            out.append(extinf); out.append(stream); out.append("")
        total += len(voa)
        print(f"VOA Learning English VOD: {len(voa)} videos", flush=True)
    out = _apply_group_moves(out)
    with open("playlist.m3u", "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"Total: {total}", flush=True)


if __name__ == "__main__":
    main()
