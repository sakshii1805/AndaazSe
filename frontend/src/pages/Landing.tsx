import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { AudioLines, Eye, GitCompareArrows, Mic, ScrollText, ShieldCheck, Sparkles, Timer } from 'lucide-react'
import { JaaliAccent, OrnamentalDivider } from '../components/Motifs'

const fade = { initial: { opacity: 0, y: 18 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true }, transition: { duration: 0.5 } }

const STEPS = [
  { Icon: Mic, title: 'Record', text: 'Film or record Dadi cooking, talking the way she always does.' },
  { Icon: AudioLines, title: 'Listen', text: 'Hindi, English and Hinglish are transcribed with every "thoda sa" intact.' },
  { Icon: Eye, title: 'Watch', text: 'Video frames reveal colour changes, stirring and added ingredients.' },
  { Icon: GitCompareArrows, title: 'Match', text: 'Words and actions are aligned on a timeline, with doubts flagged.' },
  { Icon: ScrollText, title: 'Cook', text: 'Get a beginner-friendly recipe that still sounds like her.' },
]

const FEATURES = [
  { Icon: ShieldCheck, title: 'Never invents measurements', text: 'If Dadi said "thoda sa", you see "thoda sa", not a made-up 2 tablespoons. Every quantity is labelled exact, approximate, traditional or needs confirmation.' },
  { Icon: Timer, title: 'Recipe tied to the recording', text: 'Tap any step to jump to that moment, see the frame, and hear her say it.' },
  { Icon: Sparkles, title: 'Her words, preserved', text: 'Original expressions and cooking wisdom sit right beside the simplified instructions.' },
]

export default function Landing() {
  return (
    <div>
      <section className="relative overflow-hidden">
        <JaaliAccent className="absolute -right-10 -top-10 h-72 w-72" />
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-14 md:grid-cols-2 md:py-20">
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
            <p className="text-sm font-medium uppercase tracking-[0.2em] text-terracotta">Andaaz Se</p>
            <h1 className="mt-3 text-5xl font-semibold leading-[1.05] sm:text-6xl">
              Recipes aren't just measured. <span className="italic text-terracotta">They're felt, seen, and passed down.</span>
            </h1>
            <p className="mt-5 max-w-lg text-lg text-cocoa">
              Record your grandmother cooking. Andaaz Se listens to what she says, watches what she does, and turns
              it into a recipe a first-time cook can follow, without losing her andaaz.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/record" className="warm-shadow rounded-full bg-terracotta px-7 py-3.5 font-medium text-white transition-colors hover:bg-terracotta-dark">
                Capture a Recipe
              </Link>
              <Link to="/recipes" className="rounded-full border border-sand bg-parchment px-7 py-3.5 font-medium text-cocoa transition-colors hover:border-terracotta/50">
                See family recipes
              </Link>
            </div>
          </motion.div>
          <motion.div initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.7, delay: 0.1 }} className="relative">
            <img src="/images/hero-kitchen.jpg" alt="Traditional Indian kitchen with a pan of halwa" className="warm-shadow-lg aspect-[4/3] w-full rounded-[2rem] object-cover" />
            <div className="warm-shadow absolute -bottom-5 left-4 max-w-[17rem] rounded-2xl border border-sand bg-parchment p-4 sm:left-[-1.5rem]">
              <p className="font-display text-xl italic leading-snug text-espresso">"Jab tak khushboo na aaye, bhunte raho."</p>
              <p className="mt-1 text-xs text-taupe">Dadi · 01:42</p>
            </div>
          </motion.div>
        </div>
      </section>

      <OrnamentalDivider className="my-6" />

      <section className="mx-auto max-w-6xl px-5 py-12">
        <motion.div {...fade} className="text-center">
          <h2 className="text-4xl font-semibold">How it works</h2>
          <p className="mt-2 text-cocoa">Five quiet helpers, one recipe worth remembering.</p>
        </motion.div>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {STEPS.map(({ Icon, title, text }, i) => (
            <motion.div key={title} {...fade} transition={{ duration: 0.45, delay: i * 0.07 }} className="warm-shadow rounded-3xl border border-sand/70 bg-parchment p-5">
              <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-terracotta-soft text-terracotta">
                <Icon size={20} />
              </div>
              <p className="mt-4 text-xs font-semibold uppercase tracking-widest text-taupe">Step {i + 1}</p>
              <h3 className="text-2xl font-semibold">{title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-cocoa">{text}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section className="bg-linen/70 py-14">
        <div className="mx-auto grid max-w-6xl gap-6 px-5 md:grid-cols-3">
          {FEATURES.map(({ Icon, title, text }, i) => (
            <motion.div key={title} {...fade} transition={{ duration: 0.45, delay: i * 0.08 }} className="rounded-3xl bg-parchment p-6 warm-shadow">
              <Icon className="text-terracotta" size={26} />
              <h3 className="mt-3 text-2xl font-semibold">{title}</h3>
              <p className="mt-2 text-cocoa">{text}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-3xl px-5 py-16 text-center">
        <h2 className="text-4xl font-semibold">Let's capture a recipe that deserves to be remembered.</h2>
        <Link to="/record" className="warm-shadow mt-7 inline-block rounded-full bg-terracotta px-8 py-3.5 font-medium text-white transition-colors hover:bg-terracotta-dark">
          Capture a Recipe
        </Link>
      </section>
    </div>
  )
}
