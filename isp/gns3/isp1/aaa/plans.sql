-- ISP1 service plans (Phase 5), re-applied on every retro-aaa start. Users join a plan through radusergroup.
DELETE FROM radgroupcheck WHERE groupname IN ('hobbyist', 'unlimited', 'lab', 't60');
DELETE FROM radgroupreply WHERE groupname IN ('hobbyist', 'unlimited', 'lab', 't60');
INSERT INTO radgroupcheck (groupname, attribute, op, value) VALUES
  ('hobbyist',  'Simultaneous-Use',    ':=', '1'),
  ('hobbyist',  'Max-Monthly-Session', ':=', '72000'),  -- 20 h/month (rlm_sqlcounter monthlycounter)
  ('unlimited', 'Simultaneous-Use',    ':=', '1'),
  ('t60',       'Simultaneous-Use',    ':=', '1');      -- T5-08 test plan
INSERT INTO radgroupreply (groupname, attribute, op, value) VALUES
  ('hobbyist',  'Session-Timeout',       ':=', '7200'),
  ('hobbyist',  'Acct-Interim-Interval', ':=', '300'),
  ('unlimited', 'Idle-Timeout',          ':=', '1200'),
  ('unlimited', 'Acct-Interim-Interval', ':=', '300'),
  ('lab',       'Acct-Interim-Interval', ':=', '60'),   -- t4c1..6 scripted clients: no limits; short interim for T5-03
  ('t60',       'Session-Timeout',       ':=', '60'),
  ('t60',       'Acct-Interim-Interval', ':=', '300'),
  ('hobbyist',  'Filter-Id',             ':=', 'v34'),  -- Phase 11.1 speed profile (retro-shape): 33.6k both ways
  ('unlimited', 'Filter-Id',             ':=', 'v90');  -- 48k down / 31.2k up; lab and t60 stay unshaped
