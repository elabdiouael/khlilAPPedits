"use client";

import { motion } from "motion/react";
import { createContext, useContext, useEffect, useState } from "react";

export type Lang = "ar" | "es";

const ar = {
  langName: "العربية",
  title: "صورك بالمقاس المطلوب",
  intro: "اختر صورة واحدة أو مجلدًا كاملًا، وحدّد المقاسات بنفسك. تحصل على صور JPG أو PNG جاهزة للرفع، ولا تغادر الصور جهازك.",
  modesLabel: "طريقة العمل",
  single: "صورة واحدة",
  folder: "مجلد كامل",
  checksTitle: "تأكد بنفسك قبل الرفع",
  checks: [
    "كل البيانات ظاهرة، والسطران أسفل الصفحة كاملان.",
    "لا ظلال ولا طيات ولا انعكاس ضوء فوق الكتابة.",
    "الصورة أصلية. يضبط الموقع القصّ والاتجاه والمقاس والحجم فقط، ولا يعدّل الألوان أو البيانات.",
  ],

  notFit: (kb: number) => `لم يمكن النزول تحت ${kb} KB بهذه المقاسات. كبّر الحجم المسموح أو صغّر أقل عرض وطول.`,
  notFitPng: (kb: number) => `لم يمكن النزول تحت ${kb} KB بصيغة PNG. اختر JPG أو كبّر الحجم المسموح أو صغّر المقاس.`,
  upscaled: "الجزء المختار أصغر من أقل مقاس مطلوب فتم تكبيره، وقد تظهر الكتابة غير واضحة. صوّر الجواز من مسافة أقرب.",
  padded: "شكل الصورة طويل جدًا فأضيفت حواف بيضاء. اضبط الزوايا على صفحة الجواز فقط.",
  paddedExact: "أبعاد الصورة تختلف عن المقاس المحدد فأضيفت حواف بيضاء حتى لا تتمدد. غيّر العرض أو الطول، أو قصّ الصورة.",
  blurry: "الصورة تبدو ضبابية. ثبّت الهاتف وأعد التصوير.",
  glare: "توجد بقعة بيضاء قد تكون انعكاس ضوء. أبعد الجواز عن المصباح وأعد التصوير.",
  dark: "الصورة داكنة. أعد التصوير في ضوء النهار.",
  openError: "تعذّر فتح هذا الملف. اختر صورة JPG أو PNG أو HEIC أو WebP.",
  adaptError: "تعذّر تجهيز الصورة. أعد اختيارها أو جرّب صورة أخرى.",

  cardWords: ["اختر", "صورة", "الجواز"],
  cardLoading: "جارٍ فتح الصورة…",
  cardHint: "أو اسحبها إلى هنا، أو الصقها",
  stageLabel: "ضبط الصورة",
  editorHint: "اسحب الزوايا الأربع إلى حدود صفحة الجواز لقصّ الخلفية وتعديل الميلان.",
  rotate: "تدوير الصورة",
  uncrop: "إلغاء القص",
  opening: "جارٍ الفتح…",
  another: "اختيار صورة أخرى",
  outcomeLabel: "النتيجة",
  proofAlt: "الصورة بعد الضبط",
  width: "العرض",
  height: "الطول",
  size: "الحجم",
  format: "الصيغة",
  range: (a: number, b: number) => `من ${a} إلى ${b}`,
  exactly: (n: number) => `${n} بالضبط`,
  upTo: (kb: number) => `حتى ${kb} KB`,
  formats: "PNG أو JPG",
  download: "تنزيل الصورة",
  saveToPhotos: "حفظ في الصور",
  iosHint: "اختر «حفظ الصورة» في القائمة، فتدخل مباشرة إلى تطبيق الصور.",
  androidHint: "تنزل الصورة في المعرض، داخل ألبوم Download.",
  saveFallback: "لم تُفتح قائمة الحفظ. اضغط مطولاً على الصورة فوق واختر «إضافة إلى الصور».",
  adjusting: "جارٍ الضبط…",
  untouched: "صورتك مطابقة للمقاس من البداية، فستنزل كما هي دون أي تغيير.",
  originalImage: "الصورة الأصلية",
  corners: ["الزاوية العليا اليسرى", "الزاوية العليا اليمنى", "الزاوية السفلى اليمنى", "الزاوية السفلى اليسرى"],
  cornerHelp: (name: string) => `${name}، حرّكها بالأسهم`,

  limitsTitle: "المقاسات المطلوبة",
  limitsReset: "الرجوع للمقاسات الأصلية",
  sizeMode: "المقاس",
  exactSize: "مقاس محدد",
  sizeRange: "بين حدّين",
  imageType: "صيغة الصورة",
  allFormats: "كل الصيغ",
  allFormatsNote: "مع «كل الصيغ» تخرج الصورة JPG أو PNG.",
  minWidth: "أقل عرض",
  maxWidth: "أكبر عرض",
  minHeight: "أقل طول",
  maxHeight: "أكبر طول",
  maxKB: "أكبر حجم",
  limitsNote: "تُحفظ المقاسات في هذا المتصفح.",
  errRange: (a: number, b: number) => `رقم صحيح بين ${a} و ${b}`,
  errWidthOrder: "يجب أن يكون أكبر من أقل عرض أو مساويًا له",
  errHeightOrder: "يجب أن يكون أكبر من أقل طول أو مساويًا له",

  noImages: "لا توجد صور في ما اخترته. اختر مجلدًا فيه صور JPG أو PNG أو HEIC أو WebP.",
  batchError: "توقف الضبط بسبب خطأ غير متوقع. أعد المحاولة، أو جرّب مجلدًا أصغر.",
  dropError: "تعذّرت قراءة المجلد. اختره بزر «اختر مجلدًا» بدل السحب.",
  folderNamed: "المجلد",
  images: (n: number) => `${n} صورة`,
  others: (n: number) => `، و ${n} ملف آخر لن يُضاف إلى الملف المضغوط`,
  folderEmpty: "اختر مجلدًا فيه صور، أو اسحبه إلى هنا",
  folderNote: "تخرج الصور في ملف ZIP بنفس ترتيب المجلدات، وكل صورة بالمقاسات أعلاه. لا تغادر الصور جهازك.",
  pickFolder: "اختر مجلدًا",
  pickAnother: "اختر مجلدًا آخر",
  pickFiles: "أو اختر عدة صور",
  restart: "تغيّرت المقاسات، أعد ضبط الصور",
  start: (n: number) => `اضبط ${n} صورة`,
  working: "جارٍ الضبط",
  stop: "إيقاف",
  noneDone: "لم تُضبط أي صورة. تأكد أن الملفات صور سليمة.",
  downloadZip: "تنزيل",
  doneCount: "صورة مطابقة",
  untouchedCount: (n: number) => ` (${n} كانت مطابقة فبقيت كما هي)`,
  tooBigCount: "صورة بقيت أكبر من الحجم المسموح",
  failedCount: "صورة تعذّر فتحها",
  skippedCount: "ملف ليس صورة لم يُضف",
  showProblems: "عرض الصور التي فيها مشكل",
  failedWhy: "ملف تالف أو صيغة غير مدعومة",
  tooBigWhy: (w: number, h: number, size: string) =>
    `${w}×${h} px، ${size}. كبّر الحجم المسموح أو صغّر أقل عرض وطول.`,
};

export type Dict = typeof ar;

const es: Dict = {
  langName: "Español",
  title: "Tus fotos a la medida exacta",
  intro: "Elige una foto o una carpeta entera y fija tú las medidas. Obtienes imágenes JPG o PNG listas para subir, y nada sale de tu dispositivo.",
  modesLabel: "Modo de trabajo",
  single: "Una foto",
  folder: "Carpeta entera",
  checksTitle: "Revísalo tú antes de subir",
  checks: [
    "Todos los datos se ven y las dos líneas inferiores de la página están completas.",
    "Sin sombras, pliegues ni reflejos de luz sobre el texto.",
    "La foto es original. La web solo recorta, gira y ajusta medida y peso; no cambia colores ni datos.",
  ],

  notFit: (kb) => `No se pudo bajar de ${kb} KB con estas medidas. Sube el peso máximo o reduce el ancho y alto mínimos.`,
  notFitPng: (kb) => `No se pudo bajar de ${kb} KB en PNG. Elige JPG, sube el peso máximo o reduce las medidas.`,
  upscaled: "La zona elegida es más pequeña que la medida mínima y se ha ampliado; el texto puede verse borroso. Fotografía el pasaporte más de cerca.",
  padded: "La imagen es muy alargada y se añadieron bordes blancos. Ajusta las esquinas solo a la página del pasaporte.",
  paddedExact: "La foto no tiene las proporciones de la medida exacta y se añadieron bordes blancos para no deformarla. Cambia el ancho o el alto, o recorta la foto.",
  blurry: "La foto parece borrosa. Sujeta bien el móvil y repítela.",
  glare: "Hay una mancha blanca que puede ser un reflejo. Aleja el pasaporte de la lámpara y repite la foto.",
  dark: "La foto está oscura. Repítela con luz de día.",
  openError: "No se pudo abrir este archivo. Elige una imagen JPG, PNG, HEIC o WebP.",
  adaptError: "No se pudo preparar la imagen. Vuelve a elegirla o prueba con otra.",

  cardWords: ["Elige", "la foto", "del pasaporte"],
  cardLoading: "Abriendo la foto…",
  cardHint: "o arrástrala aquí, o pégala",
  stageLabel: "Ajuste de la foto",
  editorHint: "Arrastra las cuatro esquinas a los bordes de la página del pasaporte para recortar el fondo y enderezarla.",
  rotate: "Girar la foto",
  uncrop: "Quitar recorte",
  opening: "Abriendo…",
  another: "Elegir otra foto",
  outcomeLabel: "Resultado",
  proofAlt: "La foto ajustada",
  width: "Ancho",
  height: "Alto",
  size: "Peso",
  format: "Formato",
  range: (a, b) => `de ${a} a ${b}`,
  exactly: (n) => `exactamente ${n}`,
  upTo: (kb) => `hasta ${kb} KB`,
  formats: "PNG o JPG",
  download: "Descargar la foto",
  saveToPhotos: "Guardar en Fotos",
  iosHint: "Elige «Guardar imagen» en el menú y va directo a la app Fotos.",
  androidHint: "La foto se guarda en la galería, en el álbum Download.",
  saveFallback: "No se abrió el menú. Mantén pulsada la foto de arriba y elige «Añadir a Fotos».",
  adjusting: "Ajustando…",
  untouched: "Tu foto ya cumple las medidas, así que se descarga tal cual, sin cambios.",
  originalImage: "La foto original",
  corners: ["Esquina superior izquierda", "Esquina superior derecha", "Esquina inferior derecha", "Esquina inferior izquierda"],
  cornerHelp: (name) => `${name}, muévela con las flechas`,

  limitsTitle: "Medidas requeridas",
  limitsReset: "Volver a las medidas originales",
  sizeMode: "Medida",
  exactSize: "Exacta",
  sizeRange: "Entre límites",
  imageType: "Tipo de imagen",
  allFormats: "Todos",
  allFormatsNote: "Con «Todos», la foto sale en JPG o PNG.",
  minWidth: "Ancho mínimo",
  maxWidth: "Ancho máximo",
  minHeight: "Alto mínimo",
  maxHeight: "Alto máximo",
  maxKB: "Peso máximo",
  limitsNote: "Las medidas se guardan en este navegador.",
  errRange: (a, b) => `Número entero entre ${a} y ${b}`,
  errWidthOrder: "Debe ser mayor o igual que el ancho mínimo",
  errHeightOrder: "Debe ser mayor o igual que el alto mínimo",

  noImages: "No hay imágenes en lo que elegiste. Elige una carpeta con fotos JPG, PNG, HEIC o WebP.",
  batchError: "El ajuste se detuvo por un error inesperado. Vuelve a intentarlo o prueba con una carpeta más pequeña.",
  dropError: "No se pudo leer la carpeta. Elígela con el botón «Elegir carpeta» en lugar de arrastrarla.",
  folderNamed: "Carpeta",
  images: (n) => `${n} ${n === 1 ? "imagen" : "imágenes"}`,
  others: (n) => `, y ${n} ${n === 1 ? "archivo más que no se añadirá" : "archivos más que no se añadirán"} al ZIP`,
  folderEmpty: "Elige una carpeta con fotos, o arrástrala aquí",
  folderNote: "Las fotos salen en un ZIP con la misma estructura de carpetas, cada una con las medidas de arriba. Nada sale de tu dispositivo.",
  pickFolder: "Elegir carpeta",
  pickAnother: "Elegir otra carpeta",
  pickFiles: "o elegir varias fotos",
  restart: "Las medidas cambiaron, vuelve a ajustar las fotos",
  start: (n) => `Ajustar ${n} ${n === 1 ? "imagen" : "imágenes"}`,
  working: "Ajustando",
  stop: "Detener",
  noneDone: "No se ajustó ninguna imagen. Comprueba que los archivos sean imágenes válidas.",
  downloadZip: "Descargar",
  doneCount: "imágenes correctas",
  untouchedCount: (n) => ` (${n} ya cumplían y quedaron igual)`,
  tooBigCount: "imágenes siguen pesando más de lo permitido",
  failedCount: "imágenes no se pudieron abrir",
  skippedCount: "archivos que no son imágenes no se añadieron",
  showProblems: "Ver las imágenes con problemas",
  failedWhy: "Archivo dañado o formato no compatible",
  tooBigWhy: (w, h, size) => `${w}×${h} px, ${size}. Sube el peso máximo o reduce el ancho y alto mínimos.`,
};

const DICTS: Record<Lang, Dict> = { ar, es };
const STORAGE_KEY = "lang";

type Ctx = { lang: Lang; t: Dict; setLang: (lang: Lang) => void };
const LangContext = createContext<Ctx>({ lang: "ar", t: ar, setLang: () => {} });

export function LangProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("ar");

  useEffect(() => {
    let saved: string | null = null;
    try {
      saved = localStorage.getItem(STORAGE_KEY);
    } catch {}
    if (saved === "ar" || saved === "es") setLangState(saved);
    else if (navigator.language.toLowerCase().startsWith("es")) setLangState("es");
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    root.lang = lang;
    root.dir = lang === "ar" ? "rtl" : "ltr";
    document.title = DICTS[lang].title;
  }, [lang]);

  const setLang = (next: Lang) => {
    setLangState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {}
  };

  return <LangContext.Provider value={{ lang, t: DICTS[lang], setLang }}>{children}</LangContext.Provider>;
}

export const useT = () => useContext(LangContext);

export function LangSwitch() {
  const { lang, setLang } = useT();
  return (
    <div className="lang" role="group" aria-label="Language / اللغة">
      {(Object.keys(DICTS) as Lang[]).map((l) => (
        <button key={l} type="button" lang={l} aria-pressed={lang === l} onClick={() => setLang(l)}>
          {lang === l && (
            <motion.span layoutId="lang-pill" className="pill" transition={{ type: "spring", stiffness: 420, damping: 32 }} />
          )}
          <span className="label">{DICTS[l].langName}</span>
        </button>
      ))}
    </div>
  );
}
