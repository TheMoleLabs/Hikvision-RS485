"""Regenerate the editable, self-contained SVG documentation illustrations."""
from pathlib import Path
from html import escape

OUT=Path(__file__).resolve().parents[1]/"docs"/"diagrams"
OUT.mkdir(exist_ok=True)
CSS="""
:root { color-scheme: light dark; }
.bg {fill:#f5f8fa} .tile {fill:#ffffff;stroke:#b5c5d2} .ink {fill:#172e40}
.muted {fill:#506575} .accent {fill:#087c76} .chip {fill:#e1f4ef;stroke:#74b7ab}
.line {fill:none;stroke:#087c76;stroke-width:2.5} .arrow {fill:#087c76}
.grid {stroke:#c4d2dc;stroke-width:1} .warning {fill:#fff1d6;stroke:#c78b27}
@media (prefers-color-scheme: dark) {
.bg {fill:#111b25} .tile {fill:#1b2b38;stroke:#506779} .ink {fill:#eef5f8}
.muted {fill:#b0c4d1} .accent {fill:#73d9c7} .chip {fill:#173a35;stroke:#4aa99b}
.line {stroke:#73d9c7} .arrow {fill:#73d9c7} .grid {stroke:#506779}
.warning {fill:#3a3020;stroke:#c78b27}
}
text {font-family: system-ui, 'Segoe UI', sans-serif}
.mono {font-family: ui-monospace,Consolas,monospace}
"""
def txt(x,y,s,cls="ink",size=18,weight=400,anchor="start"):
    return f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>'
def rect(x,y,w,h,cls="tile",r=10):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" class="{cls}"/>'
def path(d,arrow=True):
    return f'<path d="{d}" class="line"'+(' marker-end="url(#arrow)"' if arrow else '')+'/>'
def node(x,y,w,h,title,sub,cls="tile"):
    return rect(x,y,w,h,cls)+txt(x+w/2,y+30,title,"ink",18,650,"middle")+txt(x+w/2,y+54,sub,"muted",14,400,"middle")
def save(name,title,subtitle,body,h=300):
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{h}" viewBox="0 0 960 {h}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(subtitle)}</desc>
<style>{CSS}</style><defs><marker id="arrow" markerWidth="9" markerHeight="9" refX="7" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0 0 L7 3 L0 6Z" class="arrow"/></marker></defs>
{rect(0,0,960,h,"bg",14)}
{txt(32,31,"THEMOLELABS / READER RESEARCH","accent",12,700)}
{txt(32,64,title,"ink",27,700)}
{txt(32,88,subtitle,"muted",15)}
{body}
{txt(32,h-19,"Build. Test. Refine.","muted",12,500)}
</svg>'''
    (OUT/(name+".svg")).write_text(svg,encoding="utf-8")
b=node(32,125,255,80,"Test host","Python reference", "chip")+node(352,125,255,80,"USB–RS485","Half-duplex interface")+node(672,125,255,80,"DS-K1108MK","Legacy reader · address 1")
b+=path("M287 150 H352")+path("M607 150 H672")+path("M672 181 H607")+path("M352 181 H287")
b+=txt(480,235,"19,200 baud · 8N1 · dedicated bench · no door actuator","muted",16,500,"middle")
save("architecture","A direct link to the reader","Independent integration without a vendor controller",b,280)
b=node(32,128,230,80,"USB–RS485","Host interface")+node(697,128,230,80,"Reader","Verify label and polarity")
for y,l in [(143,"Differential A"),(165,"Differential B"),(187,"Signal reference")]:
    b+=path(f"M262 {y} H697",False)+rect(405,y-12,150,23,"bg",4)+txt(480,y+4,l,"ink",13,600,"middle")
b+=node(697,247,230,70,"Rated DC supply","Separate power source","chip")+path("M812 247 V208")+txt(32,245,"One reader first","accent",18,650)+txt(32,270,"Check termination and DIP settings","muted",15)
save("wiring","Bench connection","Logical wiring only — confirm manufacturer markings on the specific device",b,356)
def frame(name,title,subtitle,fields,note):
    b=""; x=32
    for label,value,width in fields:
        b+=rect(x,122,width-4,83,"chip" if label in ("Start","CRC") else "tile",6)
        b+=txt(x+(width-4)/2,151,label,"muted",13,600,"middle")
        b+=txt(x+(width-4)/2,179,value,"ink mono",17,650,"middle")
        x+=width
    b+=txt(32,236,note,"muted",15,500)
    save(name,title,subtitle,b,274)
frame("request-frame","Host → reader","Observed legacy request envelope",[
("Start","24",76),("Seq","nn",75),("Addr","aa",75),("Reserved","00",92),("Cmd","cc",76),("−N mod 256","ll",117),("Payload","N bytes",206),("ETX","03",76),("CRC","lo hi",102)],"Frame length N + 9  •  CRC covers start byte through ETX")
frame("response-frame","Reader → host","Observed legacy response envelope",[
("Start","42",65),("R seq","rr",65),("Addr","aa",65),("Reserved","00",82),("Reply","cc|80",80),("Echo","nn",65),("Reserved","00",82),("−N mod 256","ll",108),("Payload","N bytes",140),("ETX","03",53),("CRC","lo hi",91)],"Frame length N + 11  •  Host sequence echoed separately from reader sequence")
b=node(48,116,240,75,"Handshake","12 → 92","chip")+node(358,116,240,75,"Read version","00 → 80")+node(668,116,240,75,"Poll loop","10 → 90","chip")
b+=path("M288 153 H358")+path("M598 153 H668")
b+=path("M718 191 V218 H478 V241")+node(358,241,240,75,"Validate reply","CRC · address · echo")+path("M598 279 H858 V191")
save("session","Initialisation and session","One outstanding request; a response must match the transaction",b,364)
b=node(32,125,250,75,"Input submitted","Card or keypad PIN","chip")+node(355,125,250,75,"Pending report","Repeated on poll")+node(678,125,250,75,"Host receives","Validate and consume")
b+=path("M282 162 H355")+path("M605 162 H678")
b+=node(355,255,250,75,"Idle","No pending report","chip")+path("M803 200 V292 H605")+txt(686,280,"Clear / ACK","accent",15,650)+path("M480 200 V255")+txt(489,234,"Expiry","muted",14)
save("credentials","Credential lifecycle","Observed repeat-until-cleared or expired behaviour",b,380)
b=node(32,120,255,75,"Polling healthy","Validated replies","chip")+node(352,120,255,75,"Traffic lost","Mark unavailable","warning")+node(672,120,255,75,"Polling resumes","Revalidate transport")
b+=path("M287 156 H352")+path("M607 156 H672")
b+=node(352,250,255,75,"Potential stale event","No access decision","warning")+path("M800 195 V287 H607")+path("M352 287 H159 V195")
b+=txt(32,220,"Observed recovery after 10 s and 30 s pauses; new handshake not required in those runs.","muted",14)
save("recovery","Communication recovery","Recommended host policy, not a fully implemented state machine",b,371)
