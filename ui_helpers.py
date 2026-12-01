def spool_swatch_color(value):
    color = str(value or "#777777")[:7]
    if len(color) != 7 or not color.startswith("#"):
        return "#777777"
    return color
