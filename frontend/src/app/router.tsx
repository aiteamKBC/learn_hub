import { Award, BookOpen, Building2, ClipboardCheck, CreditCard, DollarSign, FileBarChart, LayoutDashboard, LifeBuoy, Megaphone, MessageSquare, Network, Radio, Settings, ShieldCheck, Star, Users, Wallet } from 'lucide-react'
import { lazy, Suspense, type ReactNode } from 'react'
import { createBrowserRouter, Navigate, Outlet, useLocation } from 'react-router-dom'

import { BusinessLayout } from '@/components/layout/BusinessLayout'
import { LearnerLayout } from '@/components/layout/LearnerLayout'
import { PublicLayout } from '@/components/layout/PublicLayout'
import { SiteRoot } from '@/components/layout/SiteRoot'
import { type NavSection, WorkspaceLayout } from '@/components/layout/WorkspaceLayout'
import { corporateBusinessNav, corporateBusinessRoutes, corporateConsoleRoutes, corporateLearnerRoutes } from '@/features/corporate/routes'
import { frameworksBusinessNav, frameworksBusinessRoutes, frameworksLearnerRoutes } from '@/features/frameworks/routes'
import { governanceBusinessNav, governanceBusinessRoutes, governanceLearnerRoutes } from '@/features/governance/routes'
import { hcmBusinessNav, hcmBusinessRoutes, hcmLearnerRoutes } from '@/features/hcm/routes'
import { useRoleCapabilities } from '@/features/org/api'
import { useWorkspace } from '@/features/identity/workspace'
import { useMe } from '@/features/identity/auth'
import { pmsBusinessNav, pmsBusinessRoutes, pmsLearnerRoutes } from '@/features/pms/routes'
import { HomePage } from '@/pages/HomePage'
import { NotFoundPage } from '@/pages/StatusPages'

import { PageSpinner, RequireAuth, RequireCompanyMember, RequireGuest, RequireManager, RequireRole } from './guards'
import { Moved } from '@/components/layout/Hub'

// Most pages are their own chunks. The home page stays eager so its intro video can
// appear immediately on a direct visit or refresh without an intermediate loader.
// company learner pages that now live inside a hub (learner-hubs.tsx)
// console company pages that now live inside a hub (console-hubs.tsx)
const MERGED_CORPORATE_PAGES = new Set(['corporate', 'corporate/live', 'corporate/seat-requests', 'corporate/reports'])

const MERGED_COMPANY_PAGES = new Set(['/learn/hr-profile', '/learn/cpd', '/learn/competence', '/learn/practise-ksbs', '/learn/reviews', '/learn/policies'])

const named = <K extends string>(load: () => Promise<Record<K, React.ComponentType>>, name: K) =>
  lazy(() => load().then((m) => ({ default: m[name] })))
const CatalogueHub = named(() => import('./console-hubs'), 'CatalogueHub')
const StudentsHub = named(() => import('./console-hubs'), 'StudentsHub')
const InstructorsHub = named(() => import('./console-hubs'), 'InstructorsHub')
const QualityHub = named(() => import('./console-hubs'), 'QualityHub')
const SalesHub = named(() => import('./console-hubs'), 'SalesHub')
const PricingHub = named(() => import('./console-hubs'), 'PricingHub')
const InstructorPayHub = named(() => import('./console-hubs'), 'InstructorPayHub')
const ReportsHub = named(() => import('./console-hubs'), 'ReportsHub')
const CompaniesHub = named(() => import('./console-hubs'), 'CompaniesHub')
const CompanyTrainingHub = named(() => import('./console-hubs'), 'CompanyTrainingHub')
const SiteSettingsHub = named(() => import('./console-hubs'), 'SiteSettingsHub')
const CoursesPage = named(() => import('@/pages/CoursesPage'), 'CoursesPage')
const WorkspacesPage = named(() => import('@/pages/WorkspacesPage'), 'WorkspacesPage')
const CategoryArchivePage = named(() => import('@/pages/console/CategoryArchivePage'), 'CategoryArchivePage')
const ProgrammesPage = named(() => import('@/pages/CataloguePages'), 'ProgrammesPage')
const ProgrammePage = named(() => import('@/pages/CataloguePages'), 'ProgrammePage')
const CategoryPage = named(() => import('@/pages/CataloguePages'), 'CategoryPage')
// Same course browser, embedded in the learner workspace (keeps the sidebar, no Back button).
const CoursePage = named(() => import('@/pages/CoursePage'), 'CoursePage')
const DesignPage = named(() => import('@/pages/DesignPage'), 'DesignPage')
const InfoPage = named(() => import('@/pages/InfoPage'), 'InfoPage')
const LoginPage = named(() => import('@/pages/auth/LoginPage'), 'LoginPage')
const SignupPage = named(() => import('@/pages/auth/SignupPage'), 'SignupPage')
const VerifyEmailPage = named(() => import('@/pages/auth/VerifyEmailPage'), 'VerifyEmailPage')
const ForgotPasswordPage = named(() => import('@/pages/auth/ForgotPasswordPage'), 'ForgotPasswordPage')
const ResetPasswordPage = named(() => import('@/pages/auth/ResetPasswordPage'), 'ResetPasswordPage')
const CartPage = named(() => import('@/pages/shop/CartPage'), 'CartPage')
const CheckoutSuccessPage = named(() => import('@/pages/shop/CheckoutSuccessPage'), 'CheckoutSuccessPage')
const CheckoutPayPage = named(() => import('@/pages/shop/CheckoutPayPage'), 'CheckoutPayPage')
const PlansPage = named(() => import('@/pages/shop/PlansPage'), 'PlansPage')
const InstructorProfilePage = named(() => import('@/pages/InstructorProfilePage'), 'InstructorProfilePage')
const InstructorsPage = named(() => import('@/pages/InstructorsPage'), 'InstructorsPage')
const CoInstructorsPage = named(() => import('@/pages/CoInstructorsPage'), 'CoInstructorsPage')
const CourseInstalmentsPage = named(() => import('@/pages/shop/CourseInstalmentsPage'), 'CourseInstalmentsPage')
const PlayerPage = named(() => import('@/pages/learn/PlayerPage'), 'PlayerPage')
const LmsLearningPage = named(() => import('@/pages/learn/LmsLearningPage'), 'LmsLearningPage')
const CoachingPage = named(() => import('@/pages/learner/CoachingPage'), 'CoachingPage')
const CoachWorkspacePage = named(() => import('@/pages/learner/CoachWorkspacePage'), 'CoachWorkspacePage')
const ConsoleCoachingPage = named(() => import('@/pages/console/CoachingPage'), 'ConsoleCoachingPage')
const NotificationsPage = named(() => import('@/pages/learner/NotificationsPage'), 'NotificationsPage')
const AccountPage = named(() => import('@/pages/learner/AccountPage'), 'AccountPage')
const SupportPage = named(() => import('@/pages/learner/SupportPages'), 'SupportPage')
const TicketPage = named(() => import('@/pages/learner/SupportPages'), 'TicketPage')
const VerifyPage = named(() => import('@/pages/VerifyPage'), 'VerifyPage')
const TokenBuyPage = named(() => import('@/pages/b2c/TokenBuyPage'), 'TokenBuyPage')
const TokenResultPage = named(() => import('@/pages/b2c/TokenResultPage'), 'TokenResultPage')
const PackageDetailPage = named(() => import('@/pages/b2c/PackageDetailPage'), 'PackageDetailPage')
const CheckoutReviewPage = named(() => import('@/pages/b2c/CheckoutReviewPage'), 'CheckoutReviewPage')
const ComplianceDashboard = named(() => import('@/pages/business/ComplianceDashboard'), 'ComplianceDashboard')
const CompanyRoleDashboard = named(() => import('@/pages/business/CompanyRoleDashboard'), 'CompanyRoleDashboard')
const RequirementsPage = named(() => import('@/pages/business/RequirementsPage'), 'RequirementsPage')
const ReportsPage = named(() => import('@/pages/business/ReportsPage'), 'ReportsPage')
const PeoplePage = named(() => import('@/pages/business/PeoplePage'), 'PeoplePage')
const PersonPage = named(() => import('@/pages/business/PersonPage'), 'PersonPage')
const UnitsPage = named(() => import('@/pages/business/UnitsPage'), 'UnitsPage')
const InvitesPage = named(() => import('@/pages/business/InvitesPage'), 'InvitesPage')
const LibraryPage = named(() => import('@/pages/business/LibraryPage'), 'LibraryPage')
const AssignPage = named(() => import('@/pages/business/AssignPage'), 'AssignPage')
const BillingPage = named(() => import('@/pages/business/BillingPage'), 'BillingPage')
const CompanySettingsPage = named(() => import('@/pages/business/CompanySettingsPage'), 'CompanySettingsPage')
const InvitePage = named(() => import('@/pages/InvitePage'), 'InvitePage')
const TeachPage = named(() => import('@/pages/studio/TeachPage'), 'TeachPage')
const InstructorInvitePage = named(() => import('@/pages/studio/InstructorInvitePage'), 'InstructorInvitePage')
const StudioDashboard = named(() => import('@/pages/studio/StudioDashboard'), 'StudioDashboard')
const StudioCoursesPage = named(() => import('@/pages/studio/StudioCoursesPage'), 'StudioCoursesPage')
const CourseBuilderPage = named(() => import('@/pages/studio/CourseBuilderPage'), 'CourseBuilderPage')
const StudentsPage = named(() => import('@/pages/studio/StudentsPage'), 'StudentsPage')
const GradingPage = named(() => import('@/pages/studio/GradingPage'), 'GradingPage')
const QuestionsPage = named(() => import('@/pages/studio/QuestionsPage'), 'QuestionsPage')
const ReviewsPage = named(() => import('@/pages/studio/ReviewsPage'), 'ReviewsPage')
const AnnouncementsPage = named(() => import('@/pages/studio/AnnouncementsPage'), 'AnnouncementsPage')
const StudioReportsPage = named(() => import('@/pages/studio/ReportsPage'), 'ReportsPage')
const RevenuePage = named(() => import('@/pages/studio/RevenuePage'), 'RevenuePage')
const PayoutsPage = named(() => import('@/pages/studio/PayoutsPage'), 'PayoutsPage')
const StudioLiveSessionsPage = named(() => import('@/pages/studio/LiveSessionsPage'), 'LiveSessionsPage')
const StudioCertificatesPage2 = named(() => import('@/pages/studio/CertificatesPage'), 'CertificatesPage')
const ConsoleShell = named(() => import('@/pages/console/ConsoleShell'), 'ConsoleShell')
const ConsoleDashboardPage = named(() => import('@/pages/console/DashboardPage'), 'ConsoleDashboardPage')
const LmsCourseReviewPage = named(() => import('@/pages/console/LmsCourseReviewPage'), 'LmsCourseReviewPage')
const ConsoleCommunicationsPage = named(() => import('@/pages/console/CommunicationsPage'), 'ConsoleCommunicationsPage')
const ConsoleWalletsPage = named(() => import('@/pages/console/b2c/AdminWalletPage'), 'AdminWalletPage')

// learner sidebar hubs: several existing pages as sections of one entry
const LearningHub = named(() => import('./learner-hubs'), 'LearningHub')
const BrowseHub = named(() => import('./learner-hubs'), 'BrowseHub')
const LiveCoachingHub = named(() => import('./learner-hubs'), 'LiveCoachingHub')
const AchievementsHub = named(() => import('./learner-hubs'), 'AchievementsHub')
const ProfileHub = named(() => import('./learner-hubs'), 'ProfileHub')
const BillingHub = named(() => import('./learner-hubs'), 'BillingHub')
const SkillsHub = named(() => import('./learner-hubs'), 'SkillsHub')
const ReviewsPoliciesHub = named(() => import('./learner-hubs'), 'ReviewsPoliciesHub')

const page = (el: ReactNode) => <Suspense fallback={<PageSpinner />}>{el}</Suspense>

function MatrixRedirect() {
  const location = useLocation()
  return <Navigate to={{ pathname: '/business', search: location.search, hash: '#training-matrix' }} replace />
}

const businessNav: NavSection[] = [
  { items: [{ to: '/business', label: 'Dashboard', Icon: LayoutDashboard, end: true }] },
  {
    title: 'Compliance',
    items: [
      { to: '/business/compliance-overview', label: 'Compliance overview', Icon: ShieldCheck },
      { to: '/business/matrix', label: 'Training matrix', Icon: ClipboardCheck },
      { to: '/business/requirements', label: 'Requirements', Icon: ShieldCheck },
      { to: '/business/reports', label: 'Reports', Icon: FileBarChart },
    ],
  },
  {
    title: 'People',
    items: [
      { to: '/business/people', label: 'People', Icon: Users },
      { to: '/business/units', label: 'Locations & teams', Icon: Network },
      ...hcmBusinessNav.flatMap((section) => section.items),
    ],
  },
  ...frameworksBusinessNav,
  ...pmsBusinessNav,
  ...governanceBusinessNav,
  {
    title: 'Learning',
    items: [
      { to: '/business/library', label: 'Course library', Icon: BookOpen },
    ],
  },
  ...corporateBusinessNav,
  {
    title: 'Company',
    items: [
      { to: '/business/billing', label: 'Billing', Icon: CreditCard },
      { to: '/business/settings', label: 'Settings', Icon: Building2 },
      { to: '/support', label: 'B2B support', Icon: LifeBuoy },
    ],
  },
]

const studioNav: NavSection[] = [
  {
    title: 'Main management',
    items: [
      { to: '/studio', label: 'Overview', Icon: LayoutDashboard, end: true },
      { to: '/studio/courses', label: 'My courses', Icon: BookOpen },
      { to: '/studio/students', label: 'Students & enrolments', Icon: Users },
      { to: '/studio/live-sessions', label: 'Live sessions', Icon: Radio },
    ],
  },
  {
    title: 'Teaching & quality',
    items: [
      { to: '/studio/grading', label: 'Assessments & grading', Icon: ClipboardCheck },
      { to: '/studio/questions', label: 'Q&A', Icon: MessageSquare },
      { to: '/studio/reviews', label: 'Reviews & feedback', Icon: Star },
      { to: '/studio/announcements', label: 'Communications', Icon: Megaphone },
      { to: '/studio/certificates', label: 'Certificates', Icon: Award },
    ],
  },
  {
    title: 'Business & account',
    items: [
      { to: '/studio/revenue', label: 'Sales & earnings', Icon: DollarSign },
      { to: '/studio/payouts', label: 'Payouts', Icon: Wallet },
      { to: '/studio/reports', label: 'Reports & analytics', Icon: FileBarChart },
      { to: '/support', label: 'Help & support', Icon: LifeBuoy },
      { to: '/account', label: 'Profile & settings', Icon: Settings },
    ],
  },
]

function StudioWorkspace() {
  const { data: me } = useMe()
  const { org } = useWorkspace()
  const capabilities = useRoleCapabilities()
  const instructor = !!me?.is_instructor || !!me?.is_staff
  const companyAdmin = org?.role === 'owner' || org?.role === 'admin'
  const companyHr = !!capabilities.data?.responsibilities.some((r) => r.code === 'hr_admin')
  const canAuthorCompanyCourses = !!org && (companyAdmin || companyHr)
  const allowed = instructor || canAuthorCompanyCourses
  if (!allowed && capabilities.isLoading && org) return <PageSpinner />
  if (!allowed) return <Navigate to={me?.is_staff || me?.is_instructor ? '/teach' : '/learn'} replace />
  const courseOnly = canAuthorCompanyCourses && !instructor
  const sections = courseOnly ? [{ items: studioNav[0].items.filter((item) => item.to === '/studio/courses') }] : studioNav
  return <WorkspaceLayout area={courseOnly ? 'Company courses' : 'Instructor'} sections={sections} art="blueprint" />
}

function StudioHome() {
  const { data: me } = useMe()
  const { org } = useWorkspace()
  const capabilities = useRoleCapabilities()
  const contentAuthor = !!org && (org.role === 'owner' || org.role === 'admin' || capabilities.data?.responsibilities.some((r) => r.code === 'hr_admin'))
  if (contentAuthor && !me?.is_instructor && !me?.is_staff) return <Navigate to="/studio/courses" replace />
  return page(<StudioDashboard />)
}

function InstructorOnly({ children }: { children: ReactNode }) {
  const { data: me } = useMe()
  return me?.is_instructor || me?.is_staff ? <>{children}</> : <Navigate to="/studio/courses" replace />
}

// SiteRoot applies the console's platform settings to every page: name, favicon, site
// banner, maintenance page and "guest browsing off" (components/layout/SiteRoot.tsx).
export const router = createBrowserRouter([{ element: <SiteRoot />, children: [
  {
    element: <PublicLayout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/courses', element: page(<CoursesPage />) },
      { path: '/programmes', element: page(<ProgrammesPage />) },
      { path: '/programmes/:slug', element: page(<ProgrammePage />) },
      { path: '/categories/:slug', element: page(<CategoryPage />) },
      { path: '/workspaces', element: page(<WorkspacesPage />) },
      { path: '/courses/:slug', element: page(<CoursePage />) },
      { path: '/design', element: page(<DesignPage />) },
      { path: '/about', element: page(<InfoPage />) },
      { path: '/careers', element: page(<InfoPage />) },
      { path: '/press', element: page(<InfoPage />) },
      { path: '/help', element: page(<InfoPage />) },
      { path: '/contact', element: page(<InfoPage />) },
      { path: '/accessibility', element: page(<InfoPage />) },
      { path: '/terms', element: page(<InfoPage />) },
      { path: '/privacy', element: page(<InfoPage />) },
      { path: '/cookies', element: page(<InfoPage />) },
      { path: '/plans', element: page(<PlansPage />) },
      { path: '/instructors', element: page(<InstructorsPage />) },
      { path: '/instructors/:slug', element: page(<InstructorProfilePage />) },
      { path: '/co-instructors', element: page(<CoInstructorsPage />) },
      { path: '/verify', element: page(<VerifyPage />) },
      { path: '/verify/:code', element: page(<VerifyPage />) },
      { path: '/cart', element: <RequireAuth>{page(<CartPage />)}</RequireAuth> },
      { path: '/checkout/pay/:slug', element: <RequireAuth>{page(<CheckoutPayPage />)}</RequireAuth> },
      { path: '/checkout/success', element: <RequireAuth>{page(<CheckoutSuccessPage />)}</RequireAuth> },
      {
        element: (
          <RequireAuth>
            <LearnerLayout />
          </RequireAuth>
        ),
        children: [
          // one sidebar entry, several pages as sections (see learner-hubs.tsx); old addresses redirect
          { path: '/learn', element: page(<LearningHub />) },
          { path: '/learn/browse', element: page(<BrowseHub />) },
          { path: '/learn/live', element: page(<LiveCoachingHub />), handle: { art: 'storyboard' } },
          { path: '/learn/coaching', element: <Moved to="/learn/live" section="coaching" /> },
          { path: '/learn/coaching/:planId', element: page(<CoachingPage />), handle: { art: 'bubbles' } },
          { path: '/coach', element: page(<CoachWorkspacePage />), handle: { art: 'timetable' } },
          { path: '/coach/:planId', element: page(<CoachWorkspacePage />), handle: { art: 'timetable' } },
          { path: '/learn/certificates', element: <Moved to="/learn/achievements" section="certificates" /> },
          { path: '/learn/achievements', element: page(<AchievementsHub />), handle: { art: 'guilloche' } },
          { path: '/learn/required', element: <Moved to="/learn" section="plans" /> },
          { path: '/notifications', element: page(<NotificationsPage />), handle: { art: 'signal' } },
          { path: '/billing', element: page(<BillingHub />), handle: { art: 'coins' } },
          { path: '/wishlist', element: <Moved to="/billing" section="wishlist" /> },
          { path: '/account/orders', element: <Moved to="/billing" section="orders" /> },
          { path: '/account/instalments', element: page(<CourseInstalmentsPage />), handle: { art: 'ribbons' } },
          { path: '/wallet', element: <Moved to="/billing" section="tokens" /> },
          { path: '/wallet/buy', element: page(<TokenBuyPage />), handle: { art: 'coins' } },
          { path: '/wallet/result', element: page(<TokenResultPage />), handle: { art: 'coins' } },
          { path: '/subscription', element: <Moved to="/billing" section="plan" /> },
          { path: '/packages', element: <Moved to="/learn/browse" section="packages" /> },
          { path: '/packages/:slug', element: page(<PackageDetailPage />), handle: { art: 'ribbons' } },
          { path: '/checkout/review', element: page(<CheckoutReviewPage />), handle: { art: 'ribbons' } },
          { path: '/profile', element: page(<ProfileHub />), handle: { art: 'constellation' } },
          { path: '/account', element: page(<AccountPage />), handle: { art: 'dials' } },
          { path: '/teach', element: page(<TeachPage />), handle: { art: 'blueprint' } },
          { path: '/teach/invite/:token', element: page(<InstructorInvitePage />), handle: { art: 'blueprint' } },
          { path: '/support', element: page(<SupportPage />), handle: { art: 'bubbles' } },
          { path: '/support/:id', element: page(<TicketPage />), handle: { art: 'bubbles' } },
          ...corporateLearnerRoutes,
          {
            element: <RequireCompanyMember><Outlet /></RequireCompanyMember>,
            children: [
              // pages merged into hubs: their old addresses redirect to the right section
              ...[...hcmLearnerRoutes, ...frameworksLearnerRoutes, ...pmsLearnerRoutes, ...governanceLearnerRoutes].filter(
                (r) => !r.path || !MERGED_COMPANY_PAGES.has(r.path),
              ),
              { path: '/learn/skills', element: page(<SkillsHub />), handle: { art: 'constellation' } },
              { path: '/learn/reviews', element: page(<ReviewsPoliciesHub />), handle: { art: 'ribbons' } },
              { path: '/learn/competence', element: <Moved to="/learn/skills" section="competence" /> },
              { path: '/learn/practise-ksbs', element: <Moved to="/learn/skills" section="ksbs" /> },
              { path: '/learn/policies', element: <Moved to="/learn/reviews" section="policies" /> },
              { path: '/learn/hr-profile', element: <Moved to="/profile" section="hr" /> },
              { path: '/learn/cpd', element: <Moved to="/learn/achievements" section="cpd" /> },
            ],
          },
        ],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  // the player is full-screen: its own header, no site footer
  { path: '/learn/materials/:accessId', element: <RequireAuth>{page(<LmsLearningPage />)}</RequireAuth> },
  { path: '/learn/:slug/*', element: <RequireAuth>{page(<PlayerPage />)}</RequireAuth> },
  { path: '/login', element: <RequireGuest>{page(<LoginPage />)}</RequireGuest> },
  { path: '/signup', element: <RequireGuest>{page(<SignupPage />)}</RequireGuest> },
  { path: '/account/verify-email/:key', element: page(<VerifyEmailPage />) },
  { path: '/account/password/reset', element: page(<ForgotPasswordPage />) },
  { path: '/account/password/reset/key/:key', element: page(<ResetPasswordPage />) },
  { path: '/invite/:token', element: page(<InvitePage />) },
  {
    path: '/business',
    element: (
      <RequireAuth>
        <RequireManager>
          <BusinessLayout sections={businessNav} />
        </RequireManager>
      </RequireAuth>
    ),
    children: [
      { index: true, element: page(<CompanyRoleDashboard />) },
      { path: 'compliance-overview', element: page(<ComplianceDashboard />), handle: { art: 'dials' } },
      { path: 'matrix', element: <MatrixRedirect /> },
      { path: 'requirements', element: page(<RequirementsPage />), handle: { art: 'checklist' } },
      { path: 'reports', element: page(<ReportsPage />), handle: { art: 'chartgrid' } },
      { path: 'people', element: page(<PeoplePage />), handle: { art: 'orgchart' } },
      { path: 'people/:memberId', element: page(<PersonPage />), handle: { art: 'orgchart' } },
      { path: 'units', element: page(<UnitsPage />), handle: { art: 'floorplan' } },
      { path: 'invites', element: page(<InvitesPage />), handle: { art: 'orgchart' } },
      { path: 'library', element: page(<LibraryPage />), handle: { art: 'mosaic' } },
      { path: 'assign', element: page(<AssignPage />), handle: { art: 'mosaic' } },
      { path: 'billing', element: page(<BillingPage />), handle: { art: 'ribbons' } },
      { path: 'settings', element: page(<CompanySettingsPage />), handle: { art: 'dials' } },
      ...corporateBusinessRoutes,
      ...hcmBusinessRoutes,
      ...frameworksBusinessRoutes,
      ...pmsBusinessRoutes,
      ...governanceBusinessRoutes,
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  {
    path: '/studio',
    element: (
      <RequireAuth>
        <StudioWorkspace />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <StudioHome /> },
      { path: 'courses', element: page(<StudioCoursesPage />) },
      // the builder's tabs are paths, so the curriculum can show its own artwork
      { path: 'courses/:courseId', element: page(<CourseBuilderPage />) },
      { path: 'courses/:courseId/curriculum', element: page(<CourseBuilderPage />), handle: { art: 'storyboard' } },
      { path: 'courses/:courseId/:tab', element: page(<CourseBuilderPage />) },
      { path: 'students', element: <InstructorOnly>{page(<StudentsPage />)}</InstructorOnly> },
      { path: 'live-sessions', element: <InstructorOnly>{page(<StudioLiveSessionsPage />)}</InstructorOnly>, handle: { art: 'storyboard' } },
      { path: 'certificates', element: <InstructorOnly>{page(<StudioCertificatesPage2 />)}</InstructorOnly>, handle: { art: 'guilloche' } },
      { path: 'grading', element: <InstructorOnly>{page(<GradingPage />)}</InstructorOnly> },
      { path: 'questions', element: <InstructorOnly>{page(<QuestionsPage />)}</InstructorOnly> },
      { path: 'reviews', element: <InstructorOnly>{page(<ReviewsPage />)}</InstructorOnly> },
      { path: 'announcements', element: <InstructorOnly>{page(<AnnouncementsPage />)}</InstructorOnly> },
      { path: 'revenue', element: <InstructorOnly>{page(<RevenuePage />)}</InstructorOnly>, handle: { art: 'coins' } },
      { path: 'reports', element: <InstructorOnly>{page(<StudioReportsPage />)}</InstructorOnly>, handle: { art: 'chartgrid' } },
      { path: 'payouts', element: <InstructorOnly>{page(<PayoutsPage />)}</InstructorOnly>, handle: { art: 'coins' } },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  {
    path: '/console',
    element: (
      <RequireAuth>
        <RequireRole allowed="staff">{page(<ConsoleShell />)}</RequireRole>
      </RequireAuth>
    ),
    children: [
      { index: true, element: page(<ConsoleDashboardPage />) },
      { path: 'courses', element: <CatalogueHub />, handle: { art: 'mosaic' } },
      { path: 'courses/lms/:sourceId', element: page(<LmsCourseReviewPage />), handle: { art: 'mosaic' } },
      { path: 'categories/archive', element: page(<CategoryArchivePage />), handle: { art: 'mosaic' } },
      { path: 'catalogue', element: <Moved to="/console/courses" section="programmes" /> },
      { path: 'instructors', element: <InstructorsHub />, handle: { art: 'orgchart' } },
      { path: 'students', element: <StudentsHub />, handle: { art: 'orgchart' } },
      { path: 'enrolments', element: <Moved to="/console/students" section="enrolments" /> },
      { path: 'sales', element: <SalesHub />, handle: { art: 'coins' } },
      { path: 'subscriptions', element: <Moved to="/console/sales" section="subscriptions" /> },
      { path: 'pricing', element: <PricingHub />, handle: { art: 'coins' } },
      { path: 'promotions', element: <Moved to="/console/pricing" section="promotions" /> },
      { path: 'commissions', element: <Moved to="/console/payouts" section="commissions" /> },
      { path: 'payouts', element: <InstructorPayHub />, handle: { art: 'coins' } },
      { path: 'reports', element: <ReportsHub />, handle: { art: 'chartgrid' } },
      { path: 'quality', element: <QualityHub />, handle: { art: 'stamp' } },
      { path: 'approvals', element: <Moved to="/console/quality" section="approvals" /> },
      { path: 'reviews', element: <Moved to="/console/quality" section="reviews" /> },
      { path: 'communications', element: page(<ConsoleCommunicationsPage />), handle: { art: 'bubbles' } },
      { path: 'coaching', element: page(<ConsoleCoachingPage />), handle: { art: 'bubbles' } },
      { path: 'certificates', element: <Moved to="/console/quality" section="certificates" /> },
      { path: 'companies', element: <CompaniesHub />, handle: { art: 'contours' } },
      { path: 'workforce', element: <Moved to="/console/companies" section="workforce" /> },
      { path: 'home-layout', element: <Moved to="/console/settings" section="home-layout" /> },
      { path: 'course-payments', element: <Moved to="/console/sales" section="course-payments" /> },
      { path: 'settings', element: <SiteSettingsHub />, handle: { art: 'dials' } },
      { path: 'audit', element: <Moved to="/console/settings" section="audit" /> },
      // company pages merged into console hubs (console-hubs.tsx); their old addresses redirect
      ...corporateConsoleRoutes.filter((r) => !r.path || !MERGED_CORPORATE_PAGES.has(r.path)),
      { path: 'corporate', element: <CompanyTrainingHub />, handle: { art: 'seats' } },
      { path: 'corporate/live', element: <Moved to="/console/corporate" section="live" /> },
      { path: 'corporate/seat-requests', element: <Moved to="/console/companies" section="invitations" /> },
      { path: 'corporate/reports', element: <Moved to="/console/reports" section="companies" /> },
      { path: 'token-pricing', element: <Moved to="/console/pricing" section="tokens" /> },
      { path: 'wallets', element: page(<ConsoleWalletsPage />), handle: { art: 'coins' } },
      { path: 'packages', element: <Moved to="/console/pricing" section="packages" /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  { path: '*', element: <Outlet /> },
]}])
