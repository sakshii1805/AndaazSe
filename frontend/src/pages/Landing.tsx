import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import CertaintyBadge from '../components/CertaintyBadge'
import { JaaliAccent, OrnamentalDivider } from '../components/Motifs'
import type { MeasurementCertainty } from '../types'

const fade = { initial: { opacity: 0, y: 18 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-60px' }, transition: { duration: 0.55 } }

/* Every picture on this page. To use your own photo, put the file in public/images/ and
   change the path here. Each photo shows what the words beside it are describing. */
const PHOTO = {
  hero: '/images/hero-kitchen.jpg',      // a family kitchen, someone cooking gajar halwa
  grating: '/images/step-grating.jpg',   // carrots being grated
  roasting: '/images/step-roasting.jpg', // grated carrots roasting in ghee
  simmering: '/images/step-simmering.jpg', // milk added to the carrots
  halwa: '/images/gajar-halwa.jpg',
  dal: '/images/dal-tadka.jpg',
  chai: '/images/masala-chai.jpg',
}

const PHRASES = ['thoda sa', 'andaaz se', 'achhe se', 'jab khushboo aaye', 'colour change ho jaaye', 'ek katori', 'do chammach']

const WONDERS = [
  { says: 'Thoda sa ghee daalna.', asks: 'How much is thoda sa?' },
  { says: 'Gajar ko achhe se bhunna.', asks: 'For how long? Until it looks like what?' },
  { says: 'Jab colour change ho jaaye, tab doodh daalna.', asks: 'Which colour? How do I know it has changed?' },
]

const STORY = [
  {
    time: '00:15', photo: PHOTO.grating, alt: 'Carrots being grated',
    quote: 'Ab inhe grate kar lo.',
    step: 'Grate the carrots', text: 'Wash, peel and grate the carrots evenly.',
    seen: 'The video would show carrots being grated on a steel grater.',
  },
  {
    time: '01:10', photo: PHOTO.roasting, alt: 'Grated carrots roasting in ghee',
    quote: 'Ab grated gajar daal do, aur achhe se bhuno.',
    step: 'Roast the carrots in ghee', text: 'Add the carrots to the hot ghee and keep stirring.',
    seen: 'The video would show the raw red softening and the pile shrinking. That is the stage she means by "achhe se".',
  },
  {
    time: '02:20', photo: PHOTO.simmering, alt: 'Milk added to the carrots',
    quote: 'Jab colour change ho jaaye, tab doodh daalna.',
    step: 'Add the milk at the right moment', text: 'Pour in the milk once the carrots reach the colour in the frame beside this step.',
    seen: 'The frame just before the milk goes in is saved as your visual cue.',
  },
]

const INGREDIENTS: { name: string; said: string; certainty: MeasurementCertainty }[] = [
  { name: 'Carrots', said: 'ek katori', certainty: 'traditional' },
  { name: 'Ghee', said: 'thoda sa', certainty: 'needs_confirmation' },
  { name: 'Sugar', said: 'do chammach', certainty: 'approximate' },
  { name: 'Cardamom', said: '4 pods, counted aloud', certainty: 'exact' },
]

const LABEL_MEANINGS: { certainty: MeasurementCertainty; text: string }[] = [
  { certainty: 'exact', text: 'She gave a number or counted aloud.' },
  { certainty: 'approximate', text: 'A rough amount, like two spoons.' },
  { certainty: 'traditional', text: 'A household measure, like a katori.' },
  { certainty: 'needs_confirmation', text: 'She did not say. It stays unconfirmed until you do.' },
]

const REMEMBERED = [
  { title: "Dadi's Gajar Ka Halwa", note: 'Slow-roasted in ghee, finished with dry fruits', img: PHOTO.halwa },
  { title: "Nani's Punjabi Dal Tadka", note: 'The tadka goes in last, sizzling', img: PHOTO.dal },
  { title: "Dadi's Adrak Elaichi Chai", note: 'Ginger first, then the cardamom', img: PHOTO.chai },
]

export default function Landing() {
  return (
    <div className="overflow-x-clip">
      {/* HERO */}
      <section className="relative">
        <JaaliAccent className="absolute -left-16 top-24 h-64 w-64 opacity-70" />
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-16 pt-12 md:grid-cols-[1.05fr_0.95fr] md:pt-16">
          <div>
            <p className="anim-left d1 font-hand text-2xl text-terracotta">for every recipe that only lives in someone's memory</p>
            <h1 className="anim-left d2 mt-2 text-6xl font-semibold leading-[0.98] sm:text-7xl">
              Dadi never <span className="italic text-terracotta">wrote it down.</span>
            </h1>
            <p className="anim-left d3 mt-6 max-w-xl text-lg leading-relaxed text-cocoa">
              She says <em>thoda sa</em>. She says <em>jab khushboo aaye</em>. She knows exactly what she means.
              Andaaz Se listens, watches the pan, and writes the recipe down for you, in a way a first-time cook can follow,
              with her own words kept right beside every step.
            </p>
            <div className="anim-up d4 mt-8 flex flex-wrap items-center gap-4">
              <Link to="/record" className="btn-shine btn-press warm-shadow inline-flex items-center gap-2 rounded-full bg-terracotta px-8 py-4 text-lg font-medium text-white transition-colors hover:bg-terracotta-dark">
                Capture a Recipe <ArrowRight size={18} />
              </Link>
              <Link to="/recipes" className="text-lg font-medium text-terracotta-dark underline decoration-terracotta/40 underline-offset-4 hover:decoration-terracotta">
                See recipes already saved
              </Link>
            </div>
          </div>

          <div className="anim-right d2 relative">
            <div className="photo-zoom warm-shadow-lg overflow-hidden rounded-2xl">
              <img src={PHOTO.hero} alt="Someone stirring gajar ka halwa in a brass kadhai" className="aspect-[4/3] w-full object-cover" />
            </div>
            <p className="warm-shadow absolute bottom-4 left-4 rounded-full bg-parchment/95 px-4 py-1.5 font-hand text-2xl text-cocoa">"achhe se bhuno"</p>
          </div>
        </div>
      </section>

      {/* SCROLLING PHRASES */}
      <div className="marquee border-y border-sand/70 bg-linen/60 py-3" aria-hidden="true">
        <div className="marquee-track">
          {[0, 1].map((copy) => (
            <div key={copy} className="flex gap-12">
              {PHRASES.map((p) => (
                <span key={`${copy}-${p}`} className="font-hand whitespace-nowrap text-3xl text-terracotta">
                  {p} <span className="text-saffron">✦</span>
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>

      <OrnamentalDivider className="my-4" />

      {/* THE PROBLEM, IN HER WORDS */}
      <section className="mx-auto max-w-5xl px-5 py-16">
        <motion.div {...fade} className="text-center">
          <h2 className="text-5xl font-semibold">She knows exactly what she means. <span className="italic text-terracotta">You don't. Yet.</span></h2>
          <p className="mx-auto mt-3 max-w-2xl text-cocoa">Traditional cooking runs on experience, not measurements. Here is what that sounds like to someone cooking it for the first time.</p>
        </motion.div>
        <div className="reveal ruled warm-shadow mx-auto mt-10 max-w-3xl rounded-xl border border-sand px-6 pb-3 pt-6 sm:px-10">
          {WONDERS.map((w, i) => (
            <div key={w.says} className={`${i % 2 ? 'reveal-right' : 'reveal-left'} grid items-center gap-x-6 sm:grid-cols-2`} style={{ minHeight: '72px' }}>
              <p className="font-hand text-3xl leading-[36px] text-espresso">"{w.says}"</p>
              <p className="text-cocoa sm:text-right"><span className="text-terracotta">→</span> {w.asks}</p>
            </div>
          ))}
        </div>
        <p className="reveal font-hand mt-6 text-center text-3xl text-terracotta">Andaaz Se keeps her words, and answers from the video.</p>
      </section>

      {/* HOW IT WORKS: EACH SPOKEN LINE NEXT TO WHAT IT LOOKS LIKE */}
      <section className="bg-linen/70 py-16">
        <div className="mx-auto max-w-5xl px-5">
          <motion.div {...fade} className="text-center">
            <h2 className="text-5xl font-semibold">From her kitchen to your recipe</h2>
            <p className="mt-3 text-sm uppercase tracking-[0.25em] text-taupe">Record · Listen · Watch · Match · Cook</p>
            <p className="mt-2 text-cocoa">An example from a Gajar Ka Halwa session: what she says, and what you would see.</p>
          </motion.div>

          <div className="mt-12 space-y-14">
            {STORY.map((s, i) => (
              <article key={s.time} className={`grid items-center gap-8 md:grid-cols-2 ${i % 2 ? 'md:[&>div:first-child]:order-2' : ''}`}>
                <div className={`${i % 2 ? 'reveal-right' : 'reveal-left'} relative`}>
                  <div className="photo-zoom warm-shadow-lg overflow-hidden rounded-2xl">
                    <img src={s.photo} alt={s.alt} loading="lazy" className="aspect-[4/3] w-full object-cover" />
                  </div>
                  <span className="warm-shadow absolute left-3 top-3 rounded-full bg-parchment/95 px-3 py-1 text-sm font-medium text-cocoa">at {s.time}</span>
                </div>
                <div className={i % 2 ? 'reveal-left' : 'reveal-right'}>
                  <p className="text-xs font-semibold uppercase tracking-[0.2em] text-taupe">She says</p>
                  <p className="font-hand text-4xl leading-tight text-espresso">"{s.quote}"</p>
                  <p className="mt-5 text-xs font-semibold uppercase tracking-[0.2em] text-terracotta">Andaaz Se writes</p>
                  <h3 className="text-3xl font-semibold">Step {i + 1}: {s.step}</h3>
                  <p className="mt-1 text-cocoa">{s.text}</p>
                  <p className="mt-3 rounded-2xl border-l-4 border-saffron bg-saffron-soft px-4 py-2.5 text-sm text-cocoa">{s.seen}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* THE PROMISE */}
      <section className="mx-auto grid max-w-5xl items-center gap-12 px-5 py-20 md:grid-cols-2">
        <div className="reveal-left">
          <h2 className="text-5xl font-semibold leading-tight">If she said <span className="italic text-terracotta">"thoda sa"</span>, you'll see "thoda sa".</h2>
          <p className="mt-4 text-lg leading-relaxed text-cocoa">
            Andaaz Se never turns a gesture into grams. Every amount is labelled by how sure we are. When the video clearly shows an amount,
            we offer it as a suggestion you can accept. Otherwise it stays unconfirmed until you tell us.
          </p>
        </div>

        {/* Click the card to flip it: ingredients on the front, what each label means on the back */}
        <div className="reveal-right">
          <label className="flip">
            <input type="checkbox" className="sr-only" aria-label="Flip the recipe card to see what each label means" />
            <span className="flip-inner">
              <span className="flip-front ruled warm-shadow block rounded-xl border border-sand p-6">
                <span className="font-hand block text-3xl text-terracotta">Ingredients</span>
                <ul className="mt-1">
                  {INGREDIENTS.map((ing) => (
                    <li key={ing.name} className="flex flex-wrap items-center justify-between gap-x-3" style={{ minHeight: '54px' }}>
                      <span><span className="text-lg font-medium">{ing.name}</span> <span className="font-hand text-2xl text-cocoa">· {ing.said}</span></span>
                      <CertaintyBadge certainty={ing.certainty} />
                    </li>
                  ))}
                </ul>
                <span className="mt-2 block text-xs text-taupe">Example. Your recipes show what was actually said. <span className="font-hand text-base text-terracotta">Tap to flip ↻</span></span>
              </span>
              <span className="flip-back ruled warm-shadow block rounded-xl border border-sand p-6">
                <span className="font-hand block text-3xl text-terracotta">What the labels mean</span>
                <ul className="mt-1">
                  {LABEL_MEANINGS.map((l) => (
                    <li key={l.certainty} className="flex items-center gap-3" style={{ minHeight: '54px' }}>
                      <CertaintyBadge certainty={l.certainty} />
                      <span className="text-sm text-cocoa">{l.text}</span>
                    </li>
                  ))}
                </ul>
                <span className="mt-2 block font-hand text-base text-terracotta">Tap to flip back ↻</span>
              </span>
            </span>
          </label>
        </div>
      </section>

      {/* ALREADY REMEMBERED */}
      <section className="mx-auto max-w-6xl px-5 pb-20">
        <motion.div {...fade} className="text-center">
          <h2 className="text-5xl font-semibold">Recipes already remembered</h2>
        </motion.div>
        <div className="mt-10 grid gap-8 sm:grid-cols-3">
          {REMEMBERED.map((r, i) => (
            <div key={r.title} className={i === 0 ? 'reveal-left' : i === 2 ? 'reveal-right' : 'reveal'}>
              <Link to="/recipes" className="group lift block">
                <div className="photo-zoom warm-shadow overflow-hidden rounded-2xl">
                  <img src={r.img} alt={r.title} loading="lazy" className="aspect-[4/3] w-full object-cover" />
                </div>
                <h3 className="mt-4 text-2xl font-semibold group-hover:text-terracotta-dark">{r.title}</h3>
                <p className="text-sm text-cocoa">{r.note}</p>
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* CLOSING */}
      <section className="bg-linen/70 px-5 py-16 text-center">
        <img src="/logo.png" alt="Andaaz Se: a smiling grandmother with a wooden spoon behind a pot on wheels" loading="lazy" className="float mx-auto h-44 w-auto" />
        <h2 className="reveal mx-auto mt-4 max-w-2xl text-4xl font-semibold sm:text-5xl">Let's capture a recipe that deserves to be remembered.</h2>
        <Link to="/record" className="btn-shine btn-press warm-shadow mt-8 inline-flex items-center gap-2 rounded-full bg-terracotta px-8 py-4 text-lg font-medium text-white transition-colors hover:bg-terracotta-dark">
          Capture a Recipe <ArrowRight size={18} />
        </Link>
      </section>
    </div>
  )
}
