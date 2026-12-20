import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useEffect } from 'react'

const navClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-full px-4 py-2 text-sm font-medium transition-colors ${
    isActive ? 'bg-terracotta-soft text-terracotta-dark' : 'text-cocoa hover:text-terracotta-dark'
  }`

export default function Layout() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div className="paper-grain flex min-h-screen flex-col bg-cream text-espresso">
      <header className="sticky top-0 z-30 border-b border-sand/70 bg-cream/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3">
          <Link to="/" className="flex items-center gap-2.5">
            <img src="/logo.png" alt="Andaaz Se logo" className="h-12 w-auto" />
            <span className="font-display text-2xl font-semibold tracking-tight">Andaaz Se</span>
          </Link>
          <nav className="flex items-center gap-1">
            <NavLink to="/recipes" className={navClass}>
              My Family Recipes
            </NavLink>
            <Link
              to="/record"
              className="ml-2 hidden rounded-full bg-terracotta px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-terracotta-dark sm:block"
            >
              Capture a Recipe
            </Link>
          </nav>
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-sand/70 py-8 text-center text-sm text-taupe">
        <p className="font-display text-lg italic text-cocoa">
          Recipes aren't just measured. They're felt, seen, and passed down.
        </p>
        <img src="/logo.png" alt="" aria-hidden="true" className="mx-auto mt-4 h-16 w-auto opacity-90" />
        <p className="mt-2">Andaaz Se · Made to keep family kitchens alive</p>
      </footer>
    </div>
  )
}
