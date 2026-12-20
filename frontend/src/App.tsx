import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import Landing from './pages/Landing'
import Record from './pages/Record'
import Processing from './pages/Processing'
import Recipe from './pages/Recipe'
import Recipes from './pages/Recipes'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Landing />} />
        <Route path="/record" element={<Record />} />
        <Route path="/processing/:recordingId" element={<Processing />} />
        <Route path="/recipes" element={<Recipes />} />
        <Route path="/recipes/:recipeId" element={<Recipe />} />
        <Route path="/share/:token" element={<Recipe />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-6 py-24 text-center">
      <h1 className="text-4xl font-semibold text-espresso">This page wandered off</h1>
      <p className="mt-3 text-cocoa">Let's get you back to the kitchen.</p>
      <a href="/" className="mt-6 inline-block rounded-full bg-terracotta px-6 py-3 text-white hover:bg-terracotta-dark">
        Back home
      </a>
    </div>
  )
}
