"""Build public GitHub activity panels for the profile README."""
import calendar
import json
import os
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
        weeks { contributionDays { date contributionCount } }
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
            name = edge['node']['name']
            languages['Python' if name == 'Jupyter Notebook' else name] += edge['size']
    stats = [('Public repositories', user['repositories']['totalCount']),
             ('Stars earned', sum(r['stargazerCount'] for r in repos)),
             ('Forks received', sum(r['forkCount'] for r in repos)),
             ('Followers', user['followers']['totalCount'])]
    return user['contributionsCollection']['contributionCalendar'], stats, languages


def monthly_activity(weeks):
    totals = Counter()
    for week in weeks:
        for day in week['contributionDays']:
            totals[day['date'][:7]] += day['contributionCount']
    return [(calendar.month_abbr[int(key[-2:])], totals[key])
            for key in sorted(totals)[-6:]]


def text(x, y, value, size=15, color='muted', weight=400, anchor='start'):
    return (f'<text x="{x}" y="{y}" fill="{colors.get(color,color)}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def rect(x,y,w,h,fill,r=4):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'


def panels(cal, stats, langs):
    months = monthly_activity(cal['weeks'])
    result = ['<svg xmlns="http://www.w3.org/2000/svg" width="930" height="212" viewBox="0 0 930 212" font-family="Segoe UI,Arial,sans-serif">',
              '<title>GitHub stats, monthly contributions and most used languages</title>']
    for x, title in zip((1,309,617), ('GitHub Stats','Monthly Contributions','Most Used Languages')):
        result.append(f'<rect x="{x}" y="1" width="{296 if x!=617 else 312}" height="210" fill="{colors["bg"]}" stroke="{colors["line"]}" rx="13"/>')
        result.append(text(x+20,35,title,19,'main',700))
    for i,(label,number) in enumerate(stats):
        y = 75+35*i
        result.extend([text(21,y,label,16),text(275,y,f'{number:,}',18,'main',600,'end')])
    peak = max([1] + [n for _, n in months])
    result.append(rect(329,162,256,1,colors['line']))
    for i,(month,count) in enumerate(months):
        center = 349 + 43*i
        height = 80 * count / peak
        if count:
            result.append(rect(center-12,162-height,24,height,colors['accent'],3))
        result.append(text(center,154-height,f'{count:,}',13,'main',600,'middle'))
        result.append(text(center,187,month,13,'muted',400,'middle'))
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


if __name__ == '__main__':
    cal, stats, languages = metrics()
    for suffix, colors in [
        ('',dict(bg='#ffffff',line='#d1d9e0',main='#1f2328',muted='#506070',accent='#7045ce')),
        ('-dark',dict(bg='#0d1117',line='#30363d',main='#f0f6fc',muted='#a6b3c2',accent='#b69aff'))
    ]:
        data = panels(cal, stats, languages)
        ElementTree.fromstring(data)
        Path('dist').mkdir(exist_ok=True)
        Path(f'dist/profile-stats{suffix}.svg').write_text(data)
