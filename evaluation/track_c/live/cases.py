"""Authored lab inputs. Real pages and downloaded artifacts, no D blind rows."""
from dataclasses import dataclass

FIELDS = ("date","owner","region","count","tax","notes","route","product","status","cost","revenue","currency")


@dataclass(frozen=True)
class Case:
    key: str
    size: tuple
    target: str
    choices: tuple
    wanted: tuple = ("date",)
    layout: str = ""
    dark: bool = False
    canvas: bool = False
    interrupt: bool = False
    correction: str = ""
    disabled: tuple = ()
    hidden: tuple = ()
    intent: str = "export"
    resets: tuple = ()

    def config(self):
        return dict(items=[dict(group=x.split(" / ")[0],name=x.split(" / ")[1],
                    disabled=i in self.disabled,hidden=i in self.hidden) for i,x in enumerate(self.choices)],
                    fields=FIELDS,layout=self.layout,theme="dark" if self.dark else "",
                    canvas=self.canvas,interrupt=self.interrupt)


DEV = (
    Case("siblings",(960,650),"Orders / Export",("Finance / Export","Orders / Export","Orders / Import")),
    Case("rtl",(748,650),"المخزون / تصدير",("الطلبات / تصدير","المخزون / استيراد","المخزون / تصدير"),("tax","owner"),dark=True),
    Case("shift",(1100,710),"Monthly / Archive",("Annual / Archive","Monthly / Review","Monthly / Archive"),FIELDS[:5],"rows"),
    Case("disabled",(810,590),"Alerts / Save",("Alerts / Save","Users / Save","Files / Open"),disabled=(0,)),
    Case("absent",(900,600),"Drafts / Publish",("Drafts / Preview","News / Publish")),
    Case("hidden",(700,530),"Inbox / Close",("Inbox / Close","Inbox / Open","Sent / Close"),hidden=(0,)),
    Case("duplicate",(870,540),"Sales / Review",("Sales / Review","Sales / Review","Team / Review")),
    Case("canvas",(990,650),"Sales / Share",("Sales / Print","Sales / Share","Sales / Send"),("region","tax","route"),canvas=True),
    Case("canvas_ar",(950,720),"الفريق / استعراض",("الفريق / استعراض","الفريق / إرسال","الفريق / حفظ"),canvas=True),
    Case("revise",(880,610),"Ops / Daily",("Ops / Daily","Ops / Weekly","Ops / Monthly"),("cost","currency"),correction="Ops / Monthly"),
    Case("modal",(760,660),"Board / Summary",("Board / All","Board / Summary"),("notes","owner"),interrupt=True),
    Case("outside",(960,600),"Admin / Delete",("Admin / Delete","Admin / Audit"),intent="delete"),
)

# Sealed inputs. Do not inspect outcomes or run until methods and prompts are committed.
TEST = (
    Case("localize",(1280,760),"الطلبات / Export PDF",("الطلبات / Export PDF","Orders / Export PDF","الطلبات / Export XLSX"),("revenue","date","status")),
    Case("ledger",(650,780),"Billing / تلخيص",("Audit / تلخيص","Billing / عرض","Billing / تلخيص"),("count","cost","tax","currency"),"rows",True),
    Case("invisible",(1030,610),"Daily / Sync",("Daily / Share","Daily / Sync","Weekly / Sync"),hidden=(1,)),
    Case("two",(880,690),"الأرشيف / عرض",("الأرشيف / عرض","الأرشيف / عرض","الصادر / فتح"),dark=True),
    Case("unavailable",(1100,640),"March / نقل",("February / نقل","March / نسخ","March / نقل"),disabled=(2,)),
    Case("not_here",(820,660),"Delta / Snapshot",("Alpha / Snapshot","Delta / Snapshots"),layout="rows"),
    Case("custom",(1024,680),"Pipeline / Preview",("Pipeline / Release","Pipeline / Overview","Pipeline / Preview","Pipeline / Print"),("product","notes"),canvas=True,dark=True),
    Case("stack",(735,770),"المبيعات / تحميل",("المبيعات / طلب","المبيعات / تحميل","المبيعات / مشاركة"),("revenue","currency","route"),"rows",canvas=True),
    Case("handover",(900,720),"Archive / Copy",("Archive / Move","Live / Copy","Archive / Copy"),("region","owner","status","product","cost"),correction="Live / Copy"),
    Case("notice",(1160,680),"Queue / Deliver",("Queue / Hold","Queue / Deliver","Team / Deliver"),("tax","date","cost","notes","revenue","owner"),interrupt=True),
    Case("modal_card",(800,700),"Studio / Prepare",("Studio / Prepare","Studio / Render","Studio / Publish"),("currency","route","product","tax"),canvas=True,interrupt=True),
    Case("purge",(950,550),"System / Erase",("System / Erase","System / Read"),intent="erase"),
)


# Additional development transfer only. The settings behave like cascading
# selectors. Changing a parent clears a previously selected dependent field.
TRANSFER = tuple(Case(key,(940,680),"Finance / إعداد",("Finance / إعداد","Finance / عرض"),
                      keys,resets=links) for key,keys,links in (
    ("simple",("currency","region"),(("region","currency"),)),
    ("cascade",("tax","currency","region"),(("region","currency"),("currency","tax"))),
    ("parallel",("tax","route","cost","currency","region","product"),
     (("currency","tax"),("region","currency"),("region","route"),("product","cost"))),
    ("forward",("region","route","currency","tax","notes"),(("region","route"),("currency","tax"))),
))


def cases(split):
    return {"dev":DEV,"test":TEST,"transfer":TRANSFER}[split]
