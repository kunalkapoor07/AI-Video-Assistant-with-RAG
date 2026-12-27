const RULES = {
 "stop": "a an and any are as at be been but by can could did do does for from had has have how i in is it its me my of on or our should so that the their them then there they this to was we were what when where which who whom whose why will with would you your",
 "timing": "^((?:\\d{1,3}:)?[0-5]?\\d:[0-5]\\d)(?:[,.]\\d{1,3})?\\s+-->\\s+",
 "inline": "^[\\[(]?((?:\\d{1,3}:)?[0-5]?\\d:[0-5]\\d)(?:[,.]\\d{1,3})?(?:\\s*[-\u2013]\\s*(?:\\d{1,3}:)?[0-5]?\\d:[0-5]\\d)?[\\])]?\\s+(?=\\S)",
 "speaker": "^([A-Z][\\w.'\u2019-]*(?: [A-Z][\\w.'\u2019-]*){0,2}):\\s+(?=\\S)",
 "voice": "^<v(?:\\.[\\w.]+)?\\s+([^>]+)>\\s*",
 "sentence": "(?<=[.!?])\\s+(?=[\"'\u201c]?[A-Z0-9])",
 "lead": "^(?:(?:and|so|then|also|okay|ok|right|yes|yeah|great|good|sure|alright|well|thanks|fine|no problem)[,. ]+)+",
 "not_names": "The This That These Those There It He She They We You I If When What Who Where Why How And But So Then Our My Your Their His Her Its Everyone Nobody Someone Next Today Tomorrow Yesterday Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November December Yes No Maybe Also All Any Each Some Most One Two Three",
 "named_action": "^([A-Z][\\w'\u2019-]*(?: (?:and )?[A-Z][\\w'\u2019-]*)?)(?:,? (?:will|is going to|are going to|needs to|need to|has to|have to|agreed to|volunteered to|offered to|promised to|is responsible for|owns|is taking|takes)|,? (?:can|could|would) you(?: please)?|,? please) (.+)$",
 "own_action": "^(?:I will|I'll|I\u2019ll|I can|I am going to|I'm going to|I\u2019m going to|Let me|I need to|I have to) (?!be (?:honest|clear|brief)|say|think|start by|see|hear)(.+)$",
 "marked_action": "^(?:action(?: item)?|to-?do|task)s?\\s*[:\u2013-]\\s*(.+)$",
 "not_action": "\\b(?:not sure|if we|might|maybe|already)\\b",
 "decision": "\\b(?:decided|we(?: have|'ve|\u2019ve)? agreed|the team agreed|approved|signed off|settled on|going with|go with|decision is|decision:|let's keep|let's drop|final answer|is capped at|capped at)\\b",
 "undecided": "\\b(?:not (?:yet )?(?:decided|agreed|approved)|haven't (?:decided|agreed)|will decide|to be decided|if approved|who decided|have we decided)\\b",
 "question": "\\b(?:open question|unresolved|still (?:needs?|have|has) to (?:choose|decide|agree|confirm|find out|work out)|still (?:don't|do not|doesn't) know|not (?:yet )?(?:decided|agreed)|haven't (?:decided|agreed)|unclear (?:whether|if|who|how)|to be (?:confirmed|decided)|need to find out)\\b",
 "answered_question": "^(?:right|okay|ok|ready|agreed|yes|no|sorry|really|anything else|any other business|can everyone hear me|shall we (?:start|begin)|how is everyone|does that make sense|does that work|sounds good)\\b",
 "due": "\\b(?:by|before|on|due|until|this|next)\\s+((?:the )?(?:end of (?:the |this |next )?(?:day|week|month)|(?:this |next )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|tomorrow|today|tonight|next week|next month|(?:january|february|march|april|may|june|july|august|september|october|november|december) \\d{1,2}(?:st|nd|rd|th)?|\\d{1,2}(?:st|nd|rd|th)?(?: of)? (?:january|february|march|april|may|june|july|august|september|october|november|december)))\\b|\\b(today|tomorrow|tonight)\\b",
 "ask_actions": "\\b(?:action items?|actions|tasks?|to-?dos?|follow.?ups?|next steps|responsib\\w*|assigned|(?:have|has|need|needs) to do|supposed to do|working on)\\b",
 "ask_decisions": "\\b(?:decisions?|decided?|agreed?|approved?|settled)\\b",
 "ask_questions": "\\b(?:open questions?|unresolved|undecided|unanswered|still open|not decided)\\b",
 "ask_when": "^(?:when|what (?:time|date|day)|by when|how (?:long|soon))\\b",
 "ask_amount": "^how (?:much|many|long)\\b",
 "has_time": "\\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|june|july|august|september|october|november|december|\\d{1,2} may|may \\d{1,2}|today|tomorrow|week|month|days|o'clock|noon|end of)\\b",
 "has_amount": "\\b(?:\\d[\\d,.]*|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|hundred|thousand|million|half|percent)\\b"
};
const SAMPLE = {
 "title": "Website launch check-in",
 "transcript": "[00:04] Maya: Okay, let's start with the launch date for the new website.\n[00:12] Tom: The designs are finished, but the checkout page still fails on older phones.\n[00:25] Maya: Tom, can you fix the checkout page by Wednesday?\n[00:31] Tom: Yes, I will send a test build tomorrow so you can try it.\n[00:44] Maya: Great. We agreed last week that launch moves to 14 May, so that stays.\n[01:02] Ines: The support team is worried about extra calls on launch day.\n[01:08] Maya: Ines, please draft the announcement email by Monday.\n[01:15] Ines: Sure. I'll share it with the support team before Thursday.\n[01:30] Tom: Do we need a separate page for returns?\n[01:36] Maya: It's still unclear whether legal wants one. Let's leave it open.\n[01:50] Maya: We're going with the blue theme, final answer.\n[02:03] Tom: The old site can stay online for thirty days after the switch.\n[02:14] Ines: Then I'll update the help articles by the end of the week.\n[02:26] Maya: Good. We decided to skip the video on the home page, it slows everything down.\n[02:41] Tom: Who will watch the error reports on launch day?\n[02:47] Maya: Let me check with operations and come back to you."
};
