/**
 * The learner sidebar's merged pages. Each hub shows existing pages as sections; the
 * pages themselves are unchanged. Old addresses redirect here (see router.tsx, <Moved>).
 */
import { Award, BadgeCheck, BookOpen, ClipboardCheck, Coins, Compass, Crown, Heart, MessagesSquare, Notebook, Package, ReceiptText, ScrollText, Sparkles, Target, Trophy, UserRound, Video } from 'lucide-react'
import type { ComponentType } from 'react'

import { Hub } from '@/components/layout/Hub'
import { lazy } from '@/lib/prefetch'

const named = <K extends string>(load: () => Promise<Record<K, ComponentType>>, name: K) => lazy(() => load().then((m) => ({ default: m[name] })))

const MyLearningPage = named(() => import('@/pages/MyLearningPage'), 'MyLearningPage')
const RequiredTrainingPage = named(() => import('@/pages/learner/RequiredTrainingPage'), 'RequiredTrainingPage')
const BrowseCoursesPage = lazy(() => import('@/pages/CoursesPage').then((m) => ({ default: () => <m.CoursesPage embedded /> })))
const PackagesPage = named(() => import('@/pages/b2c/PackagesPage'), 'PackagesPage')
const LiveSessionsPage = named(() => import('@/pages/learner/LiveSessionsPage'), 'LiveSessionsPage')
const CoachingPage = named(() => import('@/pages/learner/CoachingPage'), 'CoachingPage')
const CertificatesPage = named(() => import('@/pages/learner/CertificatesPage'), 'CertificatesPage')
const AchievementsPage = named(() => import('@/pages/learner/AchievementsPage'), 'AchievementsPage')
const MyCpdPage = named(() => import('@/pages/learner/hcm/MyCpdPage'), 'MyCpdPage')
const ProfilePage = named(() => import('@/pages/learner/ProfilePage'), 'ProfilePage')
const MyHrProfilePage = named(() => import('@/pages/learner/hcm/MyHrProfilePage'), 'MyHrProfilePage')
const OrdersPage = named(() => import('@/pages/shop/OrdersPage'), 'OrdersPage')
const WalletPage = named(() => import('@/pages/b2c/WalletPage'), 'WalletPage')
const SubscriptionPage = named(() => import('@/pages/b2c/SubscriptionPage'), 'SubscriptionPage')
const WishlistPage = named(() => import('@/pages/shop/WishlistPage'), 'WishlistPage')
const MyCompetencePage = named(() => import('@/pages/learner/frameworks/MyCompetencePage'), 'MyCompetencePage')
const PractiseKsbsPage = named(() => import('@/pages/learner/frameworks/PractiseKsbsPage'), 'PractiseKsbsPage')
const MyReviewsPage = named(() => import('@/pages/learner/pms/MyReviewsPage'), 'MyReviewsPage')
const MyPoliciesPage = named(() => import('@/pages/learner/governance/MyPoliciesPage'), 'MyPoliciesPage')

export function LearningHub() {
  return (
    <Hub
      label="My learning"
      sections={[
        { key: 'courses', label: 'My courses', icon: <BookOpen />, element: <MyLearningPage /> },
        { key: 'plans', label: 'Training plans', icon: <ClipboardCheck />, element: <RequiredTrainingPage />, company: true },
      ]}
    />
  )
}

export function BrowseHub() {
  return (
    <Hub
      label="Browse"
      sections={[
        { key: 'courses', label: 'Courses', icon: <Compass />, element: <BrowseCoursesPage /> },
        { key: 'packages', label: 'Packages', icon: <Package />, element: <PackagesPage />, personal: true },
      ]}
    />
  )
}

export function LiveCoachingHub() {
  return (
    <Hub
      label="Live and coaching"
      sections={[
        { key: 'live', label: 'Live sessions', icon: <Video />, element: <LiveSessionsPage /> },
        { key: 'coaching', label: 'Coaching', icon: <MessagesSquare />, element: <CoachingPage /> },
      ]}
    />
  )
}

export function AchievementsHub() {
  return (
    <Hub
      label="Achievements"
      sections={[
        { key: 'certificates', label: 'Certificates', icon: <Award />, element: <CertificatesPage /> },
        { key: 'badges', label: 'Badges', icon: <Trophy />, element: <AchievementsPage /> },
        { key: 'cpd', label: 'CPD log', icon: <Notebook />, element: <MyCpdPage />, company: true },
      ]}
    />
  )
}

export function ProfileHub() {
  return (
    <Hub
      label="My profile"
      sections={[
        { key: 'profile', label: 'Profile', icon: <UserRound />, element: <ProfilePage /> },
        { key: 'hr', label: 'HR profile', icon: <BadgeCheck />, element: <MyHrProfilePage />, company: true },
      ]}
    />
  )
}

export function BillingHub() {
  return (
    <Hub
      label="Wallet and billing"
      sections={[
        { key: 'orders', label: 'Orders', icon: <ReceiptText />, element: <OrdersPage />, personal: true },
        { key: 'tokens', label: 'Tokens', icon: <Coins />, element: <WalletPage />, personal: true },
        { key: 'plan', label: 'Unlimited plan', icon: <Crown />, element: <SubscriptionPage />, personal: true },
        { key: 'wishlist', label: 'Wishlist', icon: <Heart />, element: <WishlistPage />, personal: true },
      ]}
    />
  )
}

export function SkillsHub() {
  return (
    <Hub
      label="Skills"
      sections={[
        { key: 'competence', label: 'My competence', icon: <Target />, element: <MyCompetencePage /> },
        { key: 'ksbs', label: 'Practise KSBs', icon: <Sparkles />, element: <PractiseKsbsPage /> },
      ]}
    />
  )
}

export function ReviewsPoliciesHub() {
  return (
    <Hub
      label="Reviews and policies"
      sections={[
        { key: 'reviews', label: 'My reviews', icon: <ClipboardCheck />, element: <MyReviewsPage /> },
        { key: 'policies', label: 'My policies', icon: <ScrollText />, element: <MyPoliciesPage /> },
      ]}
    />
  )
}

