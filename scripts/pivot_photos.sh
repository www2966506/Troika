#!/bin/bash
# ПИВОТ «ГОТОВЫЙ СТАРТ» · генерация 41 фото карточек (рекламная эстетика, без текста)
set -u
OUT="/home/z/my-project/download/ГОТОВЫЙ-СТАРТ-фото"
mkdir -p "$OUT"
LOG="/home/z/my-project/scripts/pivot_photos.log"
: > "$LOG"

declare -A P
P[100]="Social media content planning desk: smartphone with social feeds, laptop with colorful content calendar, coffee, modern cafe table, creative workspace, professional advertising photography, high quality, no text"
P[101]="Clean digital dashboard templates on laptop and tablet screens, colorful productivity boards, minimal desk, pastel colors, professional product photography, high quality, no text"
P[102]="Blogger workspace with laptop, notebook, camera and plant, cozy home office, morning light, content creation concept, professional advertising photography, high quality, no text"
P[103]="Organized freelancer desk with laptop showing calendar and email, headset, sticky notes, efficient remote work concept, bright office, professional photography, high quality, no text"
P[104]="Online tutor video call setup: laptop with webcam view, microphone, notebook, modern home office, friendly learning atmosphere, professional photography, high quality, no text"
P[105]="Selling digital products concept: laptop with ebook cover, smartphone, minimal desk, warm light, professional photography, high quality, no text"
P[106]="Social media manager workspace: two smartphones, laptop with analytics charts, coffee, creative agency desk, dynamic modern style, professional photography, high quality, no text"
P[107]="Custom printed t-shirts and mugs with abstract graphic designs hanging in bright studio, print on demand concept, colorful, professional product photography, high quality, no text"
P[108]="City weekend experience concept: map, camera, coffee cup, film tickets on wooden table, travel mood, warm evening light, professional photography, high quality, no text"
P[109]="Podcast recording setup: microphone, headphones, laptop with audio waveform, cozy studio with warm lamp light, professional photography, high quality, no text"
P[110]="UX audit concept: laptop with website wireframes and graphs, magnifying glass, minimal desk, blue tones, professional tech photography, high quality, no text"
P[111]="Smartphone showing chat app interface, growing subscriber charts on laptop screen, modern minimal desk, green accents, professional tech photography, high quality, no text"
P[112]="Digital detox concept: minimalist desk, closed laptop, analog clock, plant, journal and pen, calm zen atmosphere, soft light, professional photography, high quality, no text"
P[113]="AI prompt engineering concept: laptop with chat interface and glowing neural network graphics, futuristic workspace, blue purple glow, tech photography, high quality, no text"
P[114]="Fashion stylist remote work: smartphone with outfit photos, fabric swatches, lookbook sketches on bright table, elegant styling, professional photography, high quality, no text"
P[115]="Online course creation: camera on tripod pointing at desk with laptop and microphone, home studio setup, bright professional atmosphere, photography, high quality, no text"
P[116]="Personal concierge concept: smartphone with task list app, coffee cup, keys, notebook on desk, busy city window background, professional photography, high quality, no text"
P[117]="UGC creator filming product review video with smartphone on tripod, ring light, products on table, home studio, professional photography, high quality, no text"
P[118]="Online community concept: laptop with group video call grid, cozy couch, mug, warm evening light, connection atmosphere, professional photography, high quality, no text"
P[119]="Personal knowledge management: laptop with connected notes graph, notebook with mind map, minimal workspace, calm blue tones, professional photography, high quality, no text"
P[120]="Fresh green microgreens growing in trays on shelf with grow lights, home urban farm, vibrant green shoots closeup, professional food photography, high quality, no text"
P[121]="Friendly young person helping smiling elderly woman with smartphone at home, warm living room, care and patience, professional lifestyle photography, high quality, no text"
P[122]="Cute cartoon sticker pack concept: tablet with colorful emoji characters and doodles, creative workspace, playful bright style, professional photography, high quality, no text"
P[123]="Handmade scented candles with wax, wicks and dried flowers on wooden workbench, cozy artisan workshop, warm candlelight, professional product photography, high quality, no text"
P[124]="Beautifully wrapped gift boxes with ribbons and bows, kraft paper, festive but elegant composition, soft bokeh lights, professional photography, high quality, no text"
P[125]="Audio producer desk with microphone and headphones, laptop with soundwave, rainy window in background, cozy night studio, professional photography, high quality, no text"
P[126]="Outdoor mini photoshoot: photographer with camera guiding smiling couple in city park, golden hour light, candid lifestyle, professional photography, high quality, no text"
P[127]="Wireless earbuds repair workbench: small tools, spare parts, custom painted earbuds case, precise hands with tweezers, tech workshop, macro photography, high quality, no text"
P[128]="Capsule wardrobe concept: neatly folded neutral clothing on shelf, seasonal outfits flat lay, minimal aesthetic, soft daylight, professional photography, high quality, no text"
P[129]="Oyster mushrooms growing on blocks in home shelving unit, humid farm shelf with misting spray, fresh harvest closeup, professional photography, high quality, no text"
P[130]="AR filters creation: smartphone face with playful digital mask overlay, laptop with 3D face mesh editor, neon purple accents, tech photography, high quality, no text"
P[131]="Parent organizing tablet parental controls while child reads book nearby, balanced family screen time, bright living room, lifestyle photography, high quality, no text"
P[132]="Heat transfer vinyl printing: colorful stickers and iron-on designs on t-shirt, cutting plotter in background, craft workshop, professional photography, high quality, no text"
P[133]="Quiet cozy cafe corner with book, laptop and cup of tea by window, calm morning atmosphere, soft light, professional photography, high quality, no text"
P[134]="Craft kit boxes with embroidery threads, candle making supplies and macrame cords, neatly organized flat lay, colorful materials, professional photography, high quality, no text"
P[135]="Tech advisor concept: laptop with product comparison charts, smartphone, headphones on clean desk, thoughtful selection, professional photography, high quality, no text"
P[136]="Modern air purifier in bright clean living room with green plants, fresh atmosphere, sunlight through window, professional product photography, high quality, no text"
P[137]="Mood boards and playlist curation: laptop with music app, polaroid photos, magazine clippings, aesthetic collage desk, creative atmosphere, photography, high quality, no text"
P[138]="Furniture assembly master with cordless drill assembling flatpack cabinet in bright apartment, organized tools, professional lifestyle photography, high quality, no text"
P[139]="Reusable eco mesh bags with vegetables, natural cotton drawstring pouches, zero waste market style, warm natural light, professional photography, high quality, no text"
P[140]="Complete business plans mega bundle concept: stack of premium brochures and laptop with growth chart, gift box, gold accents on dark background, luxury product photography, high quality, no text"

FAIL=""
for n in $(seq 100 140); do
  if [ -s "$OUT/start_$n.jpg" ]; then echo "SKIP $n"; continue; fi
  echo "GEN $n ..." >> "$LOG"
  if z-ai image -p "${P[$n]}" -o "$OUT/start_$n.jpg" -s 1344x768 >/dev/null 2>&1; then
    echo "OK $n" >> "$LOG"
  else
    echo "FAIL $n" >> "$LOG"; FAIL="$FAIL $n"
  fi
done
echo "DONE. FAIL:${FAIL:- none}" >> "$LOG"
ls "$OUT" | wc -l >> "$LOG"
