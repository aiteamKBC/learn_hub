import { Bell, Building2, Check, Coins, Globe, GraduationCap, LayoutDashboard, LogOut, Menu as MenuIcon, Moon, PenTool, Search, Settings, Shield, ShoppingCart, Sun, User } from 'lucide-react'
import { useMemo, useState } from 'react'

import { flagEmoji, useCountry } from '@/components/layout/CountryMenu'
import { Avatar } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Menu, MenuContent, MenuItem, MenuLabel, MenuSeparator, MenuSub, MenuSubContent, MenuSubTrigger, MenuTrigger } from '@/components/ui/menu'
import { useCartCount, useCountries, useCurrencies } from '@/features/commerce/api'
import { useUnreadCount } from '@/features/engagement/api'
import { useLogout, useMe } from '@/features/identity/auth'
import { useWorkspace } from '@/features/identity/workspace'
import { cn } from '@/lib/cn'
import { useCurrency } from '@/lib/currency'
import { Link, useNavigate } from '@/lib/router'
import { useTheme } from '@/lib/theme'
import { toast } from '@/lib/toast'

type Props = {
  onDark?: boolean
  marketplaceLinks?: boolean
  onSearch?: () => void
}

/** All signed-in header controls live behind one three-line menu. This keeps every navbar
 * calm while preserving currency, theme, cart, notifications, workspaces and account routes. */
export function AuthenticatedHeaderMenu({ onDark, marketplaceLinks = false, onSearch }: Props) {
  const { data: me } = useMe()
  const { data: cart } = useCartCount()
  const unread = useUnreadCount()
  const { data: currencies } = useCurrencies()
  const { code, setCurrency } = useCurrency()
  const { data: countries } = useCountries()
  const { code: country, setCountry } = useCountry()
  const [countryQ, setCountryQ] = useState('')
  const { dark, setChoice } = useTheme()
  const currentCountry = useMemo(() => countries?.find((c) => c.code === country) ?? null, [countries, country])
  const filteredCountries = useMemo(() => {
    if (!countries) return []
    const term = countryQ.trim().toLowerCase()
    if (!term) return countries
    return countries.filter((c) => c.name.toLowerCase().includes(term) || c.code.toLowerCase().startsWith(term) || c.currency.toLowerCase().includes(term))
  }, [countries, countryQ])
  const { org, memberships, switchTo } = useWorkspace()
  const logout = useLogout()
  const navigate = useNavigate()

  if (!me) return null

  const currentCurrency = code ?? 'GBP'
  const cartCount = cart?.count ?? 0
  const unreadCount = unread.data?.unread ?? 0
  const manages = memberships.filter((m) => ['owner', 'admin', 'manager'].includes(m.role))

  return (
    <Menu>
      <MenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Open account and website controls"
          className={cn('rounded-full', onDark && 'text-white hover:bg-white/10 hover:text-white')}
        >
          <MenuIcon />
        </Button>
      </MenuTrigger>
      <MenuContent className="max-h-[calc(100dvh-24px)] w-[min(320px,calc(100vw-24px))] overflow-y-auto overscroll-contain p-2">
        <div className="flex items-center gap-3 rounded-xl bg-surface-2/75 px-3 py-3">
          <Avatar name={me.full_name || me.email} src={me.avatar_url} size="sm" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-text">{me.full_name || me.email}</p>
            <p className="truncate text-xs text-muted">{org ? org.name : 'Personal'}</p>
          </div>
        </div>

        {/* These catalogue links are already visible in the top navbar on large screens,
            so the "Explore" group only appears where the navbar collapses them (phone/tablet). */}
        {marketplaceLinks ? (
          <div className="contents xl:hidden">
            <MenuLabel className="mt-1">Explore</MenuLabel>
            <div className="grid grid-cols-2 gap-1">
              <MenuItem asChild><Link to="/courses">Courses</Link></MenuItem>
              <MenuItem asChild><Link to="/plans">Plans</Link></MenuItem>
              <MenuItem asChild><Link to="/#sales">Offers</Link></MenuItem>
              <MenuItem asChild><Link to="/instructors">Instructors</Link></MenuItem>
              <MenuItem asChild><Link to="/co-instructors">Coaches</Link></MenuItem>
            </div>
            {onSearch ? (
              <MenuItem onSelect={onSearch}>
                <Search /> Search
              </MenuItem>
            ) : null}
            <MenuSeparator />
          </div>
        ) : null}

        <MenuLabel>Quick controls</MenuLabel>
        <MenuSub>
          <MenuSubTrigger>
            <Coins /> Pay in
            <span className="ml-auto mr-1 font-semibold tabular text-primary">{currentCurrency}</span>
          </MenuSubTrigger>
          <MenuSubContent className="overflow-y-auto overscroll-contain">
            <MenuLabel>Pay in</MenuLabel>
            {(currencies ?? []).map((currency) => (
              <MenuItem key={currency.code} onSelect={() => void setCurrency(currency.code)}>
                <span className={cn('w-10 font-semibold tabular', currency.code === currentCurrency && 'text-primary')}>{currency.code}</span>
                <span className="truncate text-muted">{currency.name}</span>
                {currency.code === currentCurrency ? <Check className="ml-auto !text-primary" /> : null}
              </MenuItem>
            ))}
            <MenuSeparator />
            <div className="px-2 py-1 text-[11px] text-muted">We take payments in GBP or USD only.</div>
          </MenuSubContent>
        </MenuSub>
        <MenuSub>
          <MenuSubTrigger>
            {currentCountry ? (
              <span className="text-base leading-none" aria-hidden>
                {flagEmoji(currentCountry.code)}
              </span>
            ) : (
              <Globe />
            )}{' '}
            Country
            <span className="ml-auto mr-1 font-semibold tabular text-primary">{currentCountry?.code ?? '—'}</span>
          </MenuSubTrigger>
          <MenuSubContent className="w-[min(320px,86vw)] overflow-hidden p-0">
            <div className="border-b border-border p-2">
              <input
                type="search"
                value={countryQ}
                onChange={(e) => setCountryQ(e.target.value)}
                placeholder="Search by country or currency"
                className="w-full rounded-md border border-border bg-surface-2 px-3 py-1.5 text-sm placeholder:text-muted focus:border-primary focus:outline-none"
                aria-label="Search countries"
              />
              <p className="mt-1 px-1 text-[11px] text-muted">
                See prices in your local currency (estimate only).
              </p>
            </div>
            <div className="max-h-[min(360px,55vh)] overflow-y-auto overscroll-contain py-1">
              {filteredCountries.length === 0 ? (
                <div className="px-4 py-6 text-center text-sm text-muted">No countries match.</div>
              ) : (
                filteredCountries.map((c) => {
                  const selected = c.code === country
                  return (
                    <MenuItem
                      key={c.code}
                      onSelect={(e) => {
                        e.preventDefault()
                        void setCountry(c.code)
                      }}
                      className={cn('gap-2.5', selected && 'bg-primary-soft/40')}
                    >
                      <span className="text-lg leading-none" aria-hidden>
                        {flagEmoji(c.code)}
                      </span>
                      <span className="min-w-0 flex-1 truncate">
                        <span className="font-medium">{c.name}</span>
                        <span className="ml-1.5 text-muted">· {c.currency}</span>
                      </span>
                      {selected ? <Check className="size-4 text-primary" /> : null}
                    </MenuItem>
                  )
                })
              )}
            </div>
          </MenuSubContent>
        </MenuSub>
        <MenuItem onSelect={() => setChoice(dark ? 'light' : 'dark')}>
          {dark ? <Sun /> : <Moon />} {dark ? 'Light theme' : 'Dark theme'}
        </MenuItem>
        {me.memberships.length ? null : <MenuItem asChild>
          <Link to="/cart">
            <ShoppingCart /> Cart
            {cartCount ? <span className="ml-auto flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-bold text-on-primary tabular">{cartCount}</span> : null}
          </Link>
        </MenuItem>}
        <MenuItem asChild>
          <Link to="/notifications">
            <Bell /> Notifications
            {unreadCount ? <span className="ml-auto flex h-5 min-w-5 items-center justify-center rounded-full bg-danger px-1 text-[10px] font-bold text-white tabular">{unreadCount > 99 ? '99+' : unreadCount}</span> : null}
          </Link>
        </MenuItem>

        <MenuSeparator />
        <MenuLabel>Account</MenuLabel>
        <MenuItem asChild>
          <Link to="/learn"><GraduationCap /> My learning</Link>
        </MenuItem>
        <MenuItem asChild>
          <Link to="/account"><Settings /> Profile & settings</Link>
        </MenuItem>

        {manages.length ? (
          <MenuSub>
            <MenuSubTrigger><LayoutDashboard /> Company dashboards</MenuSubTrigger>
            <MenuSubContent>
              {manages.map((membership) => (
                <MenuItem key={membership.org_id} onSelect={() => (switchTo(membership.org_id), navigate('/business'))}>
                  <Building2 /> <span className="truncate">{membership.name}</span>
                </MenuItem>
              ))}
            </MenuSubContent>
          </MenuSub>
        ) : null}

        {me.is_instructor ? (
          <MenuItem asChild><Link to="/studio"><PenTool /> Instructor studio</Link></MenuItem>
        ) : (
          <MenuItem asChild><Link to="/teach"><PenTool /> {me.instructor_status === 'pending' ? 'Application pending' : 'Teach on LearnHub'}</Link></MenuItem>
        )}
        {me.is_staff ? <MenuItem asChild><Link to="/console"><Shield /> Admin console</Link></MenuItem> : null}

        {memberships.length ? (
          <MenuSub>
            <MenuSubTrigger><User /> Learning as</MenuSubTrigger>
            <MenuSubContent>
              <MenuItem onSelect={() => (switchTo(null), org && toast.success('Now learning as yourself'))}>
                <User /> Personal {!org ? <Check className="ml-auto !text-primary" /> : null}
              </MenuItem>
              {memberships.map((membership) => (
                <MenuItem key={membership.org_id} onSelect={() => (switchTo(membership.org_id), org?.org_id !== membership.org_id && toast.success(`Now learning as ${membership.name}`))}>
                  <Building2 /> <span className="truncate">{membership.name}</span>
                  {org?.org_id === membership.org_id ? <Check className="ml-auto !text-primary" /> : null}
                </MenuItem>
              ))}
            </MenuSubContent>
          </MenuSub>
        ) : null}

        <MenuSeparator />
        <MenuItem className="text-danger data-[highlighted]:bg-danger-soft" onSelect={() => logout.mutate()}>
          <LogOut className="!text-danger" /> Sign out
        </MenuItem>
      </MenuContent>
    </Menu>
  )
}
