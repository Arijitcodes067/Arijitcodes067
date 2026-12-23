"""Build the public activity panels and annotate Platane/snk's SVGs."""
import calendar
import json
import os
import re
import subprocess
from collections import Counter
from html import escape
from pathlib import Path
from xml.etree import ElementTree

QUERY = """
query($login:String!, $endCursor:String) {
  user(login:$login) {
    followers { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { firstDay contributionDays { date contributionCount } }
      }
    }
    repositories(first:50,after:$endCursor,ownerAffiliations:[OWNER],privacy:PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        isFork stargazerCount forkCount
        languages(first:100,orderBy:{field:SIZE,direction:DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def metrics():
    raw = subprocess.check_output(['gh','api','graphql','--paginate','--slurp',
                                   '-f','query='+QUERY,'-f','login='+os.environ['GITHUB_REPOSITORY_OWNER']])
    pages = [p['data']['user'] for p in json.loads(raw)]
    user = pages[0]
    repos = [r for page in pages for r in page['repositories']['nodes'] if not r['isFork']]
    languages = Counter()
    for repo in repos:
        for edge in repo['languages']['edges']:
            languages[edge['node']['name']] += edge['size']
    stats = [('Public repositories', user['repositories']['totalCount']),
             ('Stars earned', sum(r['stargazerCount'] for r in repos)),
             ('Forks received', sum(r['forkCount'] for r in repos)),
             ('Followers', user['followers']['totalCount'])]
    return user['contributionsCollection']['contributionCalendar'], stats, languages


def streak(weeks):
    counts = [day['contributionCount'] for w in weeks for day in w['contributionDays']]
    current = longest = active = 0
    for i, count in enumerate(counts):
        if count:
            current += 1
            active += 1
            longest = max(longest, current)
        elif i < len(counts)-1:  # today is still open
            current = 0
    return current, longest, active


def text(x, y, value, size=15, color='muted', weight=400, anchor='start'):
    return (f'<text x="{x}" y="{y}" fill="{colors.get(color,color)}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def rect(x,y,w,h,fill,r=4):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'


def panels(cal, stats, langs):
    current, longest, active = streak(cal['weeks'])
    result = ['<svg xmlns="http://www.w3.org/2000/svg" width="930" height="212" viewBox="0 0 930 212" font-family="Segoe UI,Arial,sans-serif">',
              '<title>GitHub stats, contribution streak and most used languages</title>']
    for x, title in zip((1,309,617), ('GitHub Stats','Contribution Streak','Most Used Languages')):
        result.append(f'<rect x="{x}" y="1" width="{296 if x!=617 else 312}" height="210" fill="{colors["bg"]}" stroke="{colors["line"]}" rx="13"/>')
        result.append(text(x+20,35,title,19,'main',700))
    for i,(label,number) in enumerate(stats):
        y = 75+35*i
        result.extend([text(21,y,label,16),text(275,y,f'{number:,}',18,'main',600,'end')])
    result.extend([text(329,86,current,40,'accent',700),
                   text(329+len(str(current))*24,85,'day' if current==1 else 'days',16,'accent',600),
                   text(329,110,'Current streak',14),text(583,110,'Last 12 months',13,'muted',400,'end'),
                   rect(329,126,254,1,colors['line']),
                   text(329,155,'Longest streak'),text(583,155,f'{longest} day'+('s' if longest!=1 else ''),16,'main',600,'end'),
                   text(329,187,'Active days'),text(583,187,active,16,'main',600,'end')])
    palette = ['#8b78f6','#28b795','#5198ec','#edaa46','#ef7386']
    total = sum(langs.values()) or 1
    x = 637
    result.append(rect(x,54,272,9,colors['line']))
    for i,(name,n) in enumerate(langs.most_common(5)):
        width = round(272*n/total,2)
        y = 91+i*25
        result.extend([rect(x,54,width,9,palette[i],0),rect(637,y-10,10,10,palette[i],5),
                       text(656,y,name,14,'main'),text(909,y,f'{100*n/total:.1f}%',14,'muted',500,'end')])
        x += width
    return ''.join(result)+'</svg>'


def label(svg, cal):
    weeks = cal['weeks']
    total = cal['totalContributions']
    width = max(930,len(weeks)*16+82)
    svg = re.sub(r'<svg [^>]+>',f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="276" viewBox="-62 -72 {width} 276" font-family="Segoe UI,Arial,sans-serif">',svg,count=1)
    title = f'{total:,} contributions in the last year'
    labels = ['<title>'+title+'</title>',text(-54,-49,title,19,'main',600)]
    prev = None
    months = []
    for i,w in enumerate(weeks):
        month = int(w['firstDay'][5:7])
        if month != prev:
            if months and i-months[-1][0] < 2:
                months.pop()
            months.append((i,month))
        prev = month
    for i,m in months:
        labels.append(text(i*16+1,-21,calendar.month_abbr[m],13))
    for i,day in enumerate(['Sun','Mon','Tue','Wed','Thu','Fri','Sat']):
        labels.append(text(-12,13+i*16,day,13,'muted',400,'end'))
    labels.extend([text(-54,190,'Contribution Graph',14,'muted',600),text(686,190,'Less',14)])
    for i,meaning in enumerate(['No','Low','Medium-low','Medium-high','High']):
        labels.append(f'<g><title>{meaning} contributions</title>'+rect(724+i*17,178,13,13,f'var(--c{i})',2)+'</g>')
    labels.append(text(815,190,'More',14))
    return svg.replace('</svg>',''.join(labels)+'</svg>')


if __name__ == '__main__':
    cal, stats, languages = metrics()
    for suffix, colors in [
        ('',dict(bg='#ffffff',line='#d1d9e0',main='#1f2328',muted='#506070',accent='#7045ce')),
        ('-dark',dict(bg='#0d1117',line='#30363d',main='#f0f6fc',muted='#a6b3c2',accent='#b69aff'))
    ]:
        for name, data in [('stats',panels(cal,stats,languages)),
                           ('snake',label(Path(f'dist/snake{suffix}.svg').read_text(),cal))]:
            ElementTree.fromstring(data)
            Path(f'dist/{name}{suffix}.svg').write_text(data)
