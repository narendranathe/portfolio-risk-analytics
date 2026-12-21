"""Acceptance tests and demonstration capture of the published public app."""
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import imageio_ffmpeg

ORIGIN='https://financial-data-lab.narendranath9.chatgpt.site/'
out=Path('tour')
out.mkdir(exist_ok=True)
flows={
    'filings':('', '#answer', '$11.93', [
        ('[data-preset="before"]','No supported answer'),
        ('[data-preset="first"]','$11.93'),
        ('[data-preset="later"]','$1.19'),
        ('[data-preset="apple"]','$98.767B')]),
    'settlement':('?view=settlement','#audit','Harbor is $140 short',[
        ('[data-case="retry"]','One identical retry'),
        ('[data-case="conflict"]','Two amounts'),
        ('[data-case="currency"]','EUR payout'),
        ('[data-case="clear"]','Both merchants match')])
}
with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    browser=p.chromium.launch()
    size={'width':1280,'height':900}
    for name,(path,target,start,steps) in flows.items():
        context=browser.new_context(viewport=size,record_video_dir=tmp,record_video_size=size,
                                    timezone_id='America/Chicago',reduced_motion='reduce')
        page=context.new_page()
        page.goto(ORIGIN+path,wait_until='domcontentloaded')
        expect(page.locator(target)).to_contain_text(start,timeout=15000)
        page.screenshot(path=str(out/(name+'.png')))
        vid=page.video
        page.wait_for_timeout(4500)
        for n,(button,check) in enumerate(steps):
            page.locator(button).click()
            expect(page.locator(target)).to_contain_text(check,timeout=10000)
            if n==2: page.screenshot(path=str(out/(name+'-detail.png')))
            page.wait_for_timeout(4300)
        context.close()
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-i',str(vid.path()),
             '-c:v','libx264','-pix_fmt','yuv420p','-crf','20','-movflags','+faststart','-y',str(out/(name+'.mp4'))],check=True)
        mobile=browser.new_page(viewport={'width':375,'height':812},is_mobile=True,has_touch=True)
        mobile.goto(ORIGIN+path)
        expect(mobile.locator(target)).to_contain_text(start,timeout=15000)
        mobile.screenshot(path=str(out/(name+'-mobile.png')),full_page=True)
        for selector,expected in [(None,start)]+steps:
            if selector: mobile.locator(selector).click()
            expect(mobile.locator(target)).to_contain_text(expected)
            assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
        mobile.close()
    browser.close()
