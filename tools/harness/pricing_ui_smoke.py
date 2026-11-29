"""Pricing UI contract smoke using fixtures, without database writes.

Run tools/dump_openapi.py with the backend Python first, start the frontend on
localhost:5173, then run this file with Python containing Playwright.
PRICING_BROWSER optionally selects an installed headless browser executable.
"""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from workforce_ui_smoke import Fixtures, ID

class PricingFixtures(Fixtures):
    def custom(self, ref, value):
        value = super().custom(ref, value)
        if ref == 'ConsoleCoursePriceRowOut':
            value.update(id=ID, title='Pricing smoke course', slug='pricing-smoke', status='published', is_free=False, gbp_minor=3500, tier_id=ID, tier_name='Standard', amounts=[dict(currency='GBP', exponent=2, amount_minor=3500, locked=False, regional=False),dict(currency='USD', exponent=2, amount_minor=3900, locked=True, regional=False)], pricing_type='custom', regional_count=0, instructors=['Instructor'])
        if ref == 'ConsoleCoursePricePageOut':
            value.update(next_cursor=None, currencies=['GBP','USD'])
        if ref == 'ConsolePricingOverviewOut':
            value.update(active_currencies=['GBP','USD'])
        return value
    def handle(self, route):
        path=urlsplit(route.request.url).path
        if path.endswith('/console/currencies'):
            return route.fulfill(json=[dict(code=code, name=name, exponent=2, is_active=True, stripe_supported=True, rounding='natural',rate_source='manual',latest=dict(rate=rate,date='2026-11-28',source='manual')) for code,name,rate in [('GBP','British pound','1'),('USD','US dollar','1.3')]])
        if path.endswith('/pricing/preview'):
            body=route.request.post_data_json
            base=body.get('gbp_minor',0)
            return route.fulfill(json=[dict(currency=code,exponent=2,amount_minor=0 if body.get('is_free') else body.get('overrides',{}).get(code) or amount,locked=body.get('overrides',{}).get(code) is not None,stripe_supported=True,rate_date='2026-11-28') for code,amount in [('GBP',base),('USD',round(base*1.3))]])
        if path.endswith('/pricing/rules') or path.endswith('/pricing/regional'):
            return route.fulfill(json=[])
        return super().handle(route)

schema=json.loads((Path(__file__).resolve().parents[2] / 'logs' / 'openapi.json').read_text(encoding='utf-8'))
fixtures=PricingFixtures(schema)
fixtures.memberships=0
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('PRICING_BROWSER'), headless=True)
    context=browser.new_context(viewport={'width':1440,'height':1000})
    context.route('**/api/v1/**',fixtures.handle)
    context.route('**/_allauth/**',fixtures.handle)
    page=context.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://localhost:5173/console/pricing')
    page.get_by_role('button',name='Edit the price of Pricing smoke course').click()
    dialog=page.get_by_role('dialog')
    base=dialog.get_by_label('Base price (GBP)',exact=True)
    expect(base).to_have_value('35.00')
    custom=dialog.get_by_label('USD custom price',exact=True)
    expect(custom).to_have_value('39.00')
    base.fill('42.75')
    expect(custom).to_have_value('39.00')
    custom.fill('')
    expect(dialog.get_by_role('button',name='Save price',exact=True)).to_be_disabled()
    custom.fill('45.00')
    expect(dialog.get_by_role('button',name='Save price',exact=True)).to_be_enabled()
    dialog.get_by_role('button',name='Use automatic price').click()
    expect(custom).to_have_count(0)
    expect(dialog.get_by_role('button',name='Save price',exact=True)).to_be_enabled()
    Path('shots/pricing').mkdir(parents=True,exist_ok=True)
    page.screenshot(path='shots/pricing/direct-price-desktop.png')
    page.set_viewport_size({'width':390,'height':844})
    page.screenshot(path='shots/pricing/direct-price-mobile.png')
    assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'Mobile overflow'
    dialog.get_by_role('button',name='Save price',exact=True).click()
    expect(dialog).to_have_count(0)
    saves=[r for r in fixtures.requests if r['method']=='PUT' and '/pricing/courses/' in r['path']]
    assert saves[-1]['body']=={'is_free':False,'gbp_minor':4275,'overrides':{'USD':None}}, saves
    assert not errors, errors
    browser.close()
print('PASS: direct price, custom retention, invalid input, reset, save payload, mobile layout; fixture API only')
