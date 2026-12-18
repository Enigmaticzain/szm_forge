// Pass a Playwright Page showing CadWorkbench against an isolated CAD document store.
export async function verifyMounting(p) {
  const click = (name) => p.getByRole("button", { name }).click();
  await click("Std library");
  await click("Insert plate with linked bolts");
  await click("BOM & mass");
  await p.getByText(/mount#2: 20.00/).waitFor();
  await click("SAVE NEW");
  await p.getByText(/Saved .*revision 1/).waitFor();
  const pitch = p.getByLabel("Pitch (mm)");
  await pitch.fill("45");
  await pitch.blur();
  await click("BOM & mass");
  await p.getByText(/mount#2: 25.00/).waitFor();
  await click("SAVE REVISION");
  await p.getByText(/Saved .*revision 2/).waitFor();
  await p.getByLabel("Suppress position 2").check();
  await click("SAVE REVISION");
  await p.getByText(/Saved .*revision 3/).waitFor();
  await click("Undo mounting edit");
  await click("REOPEN + RECOMPUTE");
  await p.getByText(/Reopened .*revision 3/).waitFor();
  await click("BOM & mass");
  await p.getByText(/mount#1: -20.00/).waitFor();
  if (
    (await p.getByText(/mount#2:/).count()) ||
    !(await p.getByLabel("Suppress position 2").isChecked())
  )
    throw Error("wrong reopening");
  await p.getByLabel("Suppress position 2").uncheck();
  await p.getByLabel("Mounting layout").selectOption("polar");
  await p.getByLabel("Bolt diameter").selectOption("8");
  const verify = async () => {
    await click("BOM & mass");
    for (const [i, xy] of [
      "25.00, 4.00",
      "5.00, 24.00",
      "-15.00, 4.00",
      "5.00, -16.00",
    ].entries())
      await p.getByText(`mount#${i + 1}: ${xy}`).waitFor();
  };
  await verify();
  await p.getByLabel("Positions", { exact: false }).selectOption("2");
  await click("Undo mounting edit");
  await verify();
  await click("SAVE REVISION");
  await p.getByText(/Saved .*revision 4/).waitFor();
  await click("REOPEN + RECOMPUTE");
  await p.getByText(/Reopened .*revision 4/).waitFor();
  await verify();
  console.log("four-position browser workflow passed");
}
