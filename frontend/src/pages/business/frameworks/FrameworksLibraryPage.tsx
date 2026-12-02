import { PageHeader } from '@/components/ui/misc'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useUrlState } from '@/lib/url-state'

import { CompetenciesSection } from './CompetenciesPage'
import { MaturitySection } from './MaturityPage'

/** Merged library page: the KSB competency catalogue and department maturity reviews
 * live together under one "Frameworks library" header, split by two top-level tabs.
 * `tab` sets which one opens first (deep links from the old /maturity route pass
 * "maturity"). */
export function FrameworksLibraryPage({ tab: initial = 'competencies' }: { tab?: 'competencies' | 'maturity' }) {
  // the open tab lives in the URL (?tab=), so Back returns to it
  const { value, set } = useUrlState({ tab: { kind: 'choice', options: ['competencies', 'maturity'] as const, default: initial, push: true } })
  return (
    <>
      <PageHeader
        title="Competencies & maturity"
        description="Your skills library (KSBs) and quarterly department maturity reviews, in one place."
      />
      <Tabs value={value.tab} onValueChange={(v) => set({ tab: v })} className="grid gap-5">
        <TabsList>
          <TabsTrigger value="competencies">Competencies</TabsTrigger>
          <TabsTrigger value="maturity">Department maturity</TabsTrigger>
        </TabsList>
        <TabsContent value="competencies">
          <CompetenciesSection />
        </TabsContent>
        <TabsContent value="maturity">
          <MaturitySection />
        </TabsContent>
      </Tabs>
    </>
  )
}
