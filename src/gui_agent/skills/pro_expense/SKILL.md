---
name: pro_expense
description: How the Pro Expense app works - the add form, its sideways category row, and where saved expenses show.
app: Pro Expense
---
- On the home screen, the round + button (fb_main_add) opens the Expense Entry form: Name, Amount
  (USD), a row of categories, Note and SAVE.
- The category row (rv_category) scrolls sideways and shows four or five categories at a time. On the
  add form they come in this order: Food, Income, Housing, Social, Entertainment, Transportation,
  Clothes, Health Care, Education, Donation, Others. Each scroll moves the row by a few categories: to
  reach a later one, scroll the row itself to the right (scroll with the row's index, direction right)
  until it appears, then tap it. Scrolling left at the start does nothing, and tapping the last
  category shown does not move the row. On the edit form of a saved expense, the row starts with
  that expense's category.
- Fill Name, Amount, the category and Note before SAVE; SAVE returns to the home screen.
- A saved expense appears in the home screen's Recent list with its name and amount.
