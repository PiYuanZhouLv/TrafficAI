from PIL import Image
from rich.progress import Progress
with Progress() as pro:
    tsk2 = pro.add_task('合成图片', 7500)
    for i in range(7500):
        i1 = Image.open(f'save/{i}.png')
        i2 = Image.open(f'save/R{i}.png')
        wd = max(i1.size[0], i2.size[1])
        hi = i1.size[1] + i2.size[1]
        imgn = Image.new('RGB', (wd, hi))
        imgn.paste(i1, ((wd - i1.size[0])//2, 0))
        imgn.paste(i2, ((wd - i2.size[0])//2, i1.size[1]))
        imgn.save(f'save/FINAL{i+1}.png')
        pro.advance(tsk2)