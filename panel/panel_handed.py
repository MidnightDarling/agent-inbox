"""Which of an app's stored replies are handed to the page."""

# How many of an app's newest replies are handed to the page. Every reply that is still unread is handed over
# besides, however old: the page counts the unread ones, and what it counts must be there to be opened. So are the
# last few of every conversation within the days the user chose, for the page shows them (SAID in model/inbox.js), and
# the questions that still wait for an answer (?5, their keys as a JSON list): nothing else says that they do.
NEWEST = 50
SAID = 3
HANDED = ("select * from notes where app=?1 and (unread or k in (select value from json_each(?5)) or rowid in "
          "(select rowid from notes where app=?1 order by at desc,rowid desc limit ?2) or rowid in "
          "(select id from (select id,row_number() over (partition by talk order by at desc,id desc) as place,"
          "max(at) over (partition by talk) as latest from (select rowid as id,at,"
          "case target when '' then k else target end as talk from notes where app=?1)) "
          "where place<=?4 and latest>=?3)) order by at desc,rowid desc")
