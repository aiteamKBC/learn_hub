/**
 * The admin console's merged pages. Each hub shows existing console pages as sections; the
 * pages themselves are unchanged. Old addresses redirect here (see router.tsx, <Moved>).
 */
import { Award, BadgePercent, BarChart3, Building2, BriefcaseBusiness, CalendarDays, ClipboardList, Coins, CreditCard, GraduationCap, History, LayoutDashboard, MailCheck, Package, Percent, Receipt, Settings, Stamp, Star, Tags, Users, Wallet, BookOpen } from 'lucide-react'
import type { ComponentType } from 'react'

import { Hub } from '@/components/layout/Hub'
import { lazy } from '@/lib/prefetch'

const named = <K extends string>(load: () => Promise<Record<K, ComponentType>>, name: K) => lazy(() => load().then((m) => ({ default: m[name] })))

const CoursesPage = named(() => import('@/pages/console/CoursesPage'), 'ConsoleCoursesPage')
const CataloguePage = named(() => import('@/pages/console/CataloguePage'), 'CataloguePage')
const StudentsPage = named(() => import('@/pages/console/StudentsPage'), 'ConsoleStudentsPage')
const EnrolmentsPage = named(() => import('@/pages/console/EnrolmentsPage'), 'ConsoleEnrolmentsPage')
const ApprovalsPage = named(() => import('@/pages/console/ApprovalsPage'), 'ConsoleApprovalsPage')
const ReviewsPage = named(() => import('@/pages/console/ReviewsPage'), 'ConsoleReviewsPage')
const CertificatesPage = named(() => import('@/pages/console/CertificatesPage'), 'ConsoleCertificatesPage')
const SalesPage = named(() => import('@/pages/console/SalesPage'), 'ConsoleSalesPage')
const SubscriptionsPage = named(() => import('@/pages/console/SubscriptionsPage'), 'ConsoleSubscriptionsPage')
const CoursePaymentsPage = named(() => import('@/pages/console/CoursePaymentsPage'), 'ConsoleCoursePaymentsPage')
const PricingPage = named(() => import('@/pages/console/PricingPage'), 'ConsolePricingPage')
const PromotionsPage = named(() => import('@/pages/console/PromotionsPage'), 'ConsolePromotionsPage')
const TokenPricingPage = named(() => import('@/pages/console/b2c/TokenPricingPage'), 'TokenPricingPage')
const PackagesPage = named(() => import('@/pages/console/b2c/AdminPackagesPage'), 'AdminPackagesPage')
const PayoutsPage = named(() => import('@/pages/console/PayoutsPage'), 'ConsolePayoutsPage')
const CommissionsPage = named(() => import('@/pages/console/CommissionsPage'), 'ConsoleCommissionsPage')
const ReportsPage = named(() => import('@/pages/console/ReportsPage'), 'ConsoleReportsPage')
const CompanyReportsPage = named(() => import('@/pages/console/corporate/CorporateReportsPage'), 'ConsoleCorporateReportsPage')
const CompaniesPage = named(() => import('@/pages/console/CompaniesPage'), 'ConsoleCompaniesPage')
const WorkforcePage = named(() => import('@/pages/console/WorkforcePage'), 'WorkforcePage')
const SeatRequestsPage = named(() => import('@/pages/console/corporate/SeatRequestsPage'), 'ConsoleSeatRequestsPage')
const CompanyPackagesPage = named(() => import('@/pages/console/corporate/CorporatePackagesPage'), 'ConsoleCorporatePackagesPage')
const CompanyLivePage = named(() => import('@/pages/console/corporate/CorporateLivePage'), 'ConsoleCorporateLivePage')
const InstructorsPage = lazy(() => import('@/pages/console/InstructorsPage').then((m) => ({ default: m.ConsoleInstructorsPage })))
const FacultyPage = () => <InstructorsPage kind="faculty" />
const CoachesPage = () => <InstructorsPage kind="coaches" />
const MarketplacePage = () => <InstructorsPage kind="marketplace" />
const SettingsPage = named(() => import('@/pages/console/SettingsPage'), 'ConsoleSettingsPage')
const HomeLayoutPage = named(() => import('@/pages/console/HomeLayoutPage'), 'ConsoleHomeLayoutPage')
const AuditPage = named(() => import('@/pages/console/AuditPage'), 'ConsoleAuditPage')

export const CatalogueHub = () => (
  <Hub
    label="Courses"
    sections={[
      { key: 'courses', label: 'Courses', icon: <BookOpen />, element: <CoursesPage /> },
      { key: 'programmes', label: 'Programmes & modules', icon: <GraduationCap />, element: <CataloguePage /> },
    ]}
  />
)

export const InstructorsHub = () => (
  <Hub
    label="Instructors"
    sections={[
      { key: 'faculty', label: 'Instructors', icon: <GraduationCap />, element: <FacultyPage /> },
      { key: 'coaches', label: 'Co-instructors', icon: <Users />, element: <CoachesPage /> },
      { key: 'marketplace', label: 'Marketplace', icon: <BriefcaseBusiness />, element: <MarketplacePage /> },
    ]}
  />
)

export const StudentsHub = () => (
  <Hub
    label="Students"
    sections={[
      { key: 'students', label: 'Students', icon: <Users />, element: <StudentsPage /> },
      { key: 'enrolments', label: 'Enrolments', icon: <ClipboardList />, element: <EnrolmentsPage /> },
    ]}
  />
)

export const QualityHub = () => (
  <Hub
    label="Quality"
    sections={[
      { key: 'approvals', label: 'Approvals', icon: <Stamp />, element: <ApprovalsPage /> },
      { key: 'reviews', label: 'Reviews', icon: <Star />, element: <ReviewsPage /> },
      { key: 'certificates', label: 'Certificates', icon: <Award />, element: <CertificatesPage /> },
    ]}
  />
)

export const SalesHub = () => (
  <Hub
    label="Sales"
    sections={[
      { key: 'orders', label: 'Sales & orders', icon: <Receipt />, element: <SalesPage /> },
      { key: 'subscriptions', label: 'Subscriptions', icon: <CreditCard />, element: <SubscriptionsPage /> },
      { key: 'course-payments', label: 'Course payments', icon: <CreditCard />, element: <CoursePaymentsPage /> },
    ]}
  />
)

export const PricingHub = () => (
  <Hub
    label="Pricing and offers"
    sections={[
      { key: 'pricing', label: 'Pricing', icon: <Tags />, element: <PricingPage /> },
      { key: 'promotions', label: 'Promotions', icon: <BadgePercent />, element: <PromotionsPage /> },
      { key: 'tokens', label: 'Token pricing', icon: <Coins />, element: <TokenPricingPage /> },
      { key: 'packages', label: 'Packages', icon: <Package />, element: <PackagesPage /> },
    ]}
  />
)

export const InstructorPayHub = () => (
  <Hub
    label="Instructor pay"
    sections={[
      { key: 'payouts', label: 'Payouts', icon: <Wallet />, element: <PayoutsPage /> },
      { key: 'commissions', label: 'Commissions', icon: <Percent />, element: <CommissionsPage /> },
    ]}
  />
)

export const ReportsHub = () => (
  <Hub
    label="Reports"
    sections={[
      { key: 'platform', label: 'Platform reports', icon: <BarChart3 />, element: <ReportsPage /> },
      { key: 'companies', label: 'Company reports', icon: <Building2 />, element: <CompanyReportsPage /> },
    ]}
  />
)

export const CompaniesHub = () => (
  <Hub
    label="Companies"
    sections={[
      { key: 'companies', label: 'Companies', icon: <Building2 />, element: <CompaniesPage /> },
      { key: 'workforce', label: 'Workforce', icon: <BriefcaseBusiness />, element: <WorkforcePage /> },
      { key: 'invitations', label: 'Employee invitations', icon: <MailCheck />, element: <SeatRequestsPage /> },
    ]}
  />
)

export const CompanyTrainingHub = () => (
  <Hub
    label="Company training"
    sections={[
      { key: 'packages', label: 'Company packages', icon: <Package />, element: <CompanyPackagesPage /> },
      { key: 'live', label: 'Live training', icon: <CalendarDays />, element: <CompanyLivePage /> },
    ]}
  />
)

export const SiteSettingsHub = () => (
  <Hub
    label="Site and settings"
    sections={[
      { key: 'settings', label: 'Settings', icon: <Settings />, element: <SettingsPage /> },
      { key: 'home-layout', label: 'Home layout', icon: <LayoutDashboard />, element: <HomeLayoutPage /> },
      { key: 'audit', label: 'Audit log', icon: <History />, element: <AuditPage /> },
    ]}
  />
)
