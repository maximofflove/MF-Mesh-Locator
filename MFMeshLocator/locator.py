# -*- coding: utf-8 -*-
"""MF Mesh Locator for Mechanical ACT and IronPython 2.7."""

import re
import traceback

import clr
clr.AddReference("System.Drawing")
clr.AddReference("System.Windows.Forms")

from System.Drawing import Point as UIPosition, Size
from System.Windows.Forms import (
    AutoScaleMode, Button, CheckBox, ComboBox, ComboBoxStyle, DialogResult, Form,
    FormBorderStyle, FormStartPosition, Label, MessageBox, ScrollBars, TextBox
)
from Ansys.ACT.Interfaces.Common import SelectionTypeEnum
from Ansys.Mechanical.Graphics import Point

YELLOW = 0xFFDE26
DARK = 0x23202C
TITLE = "MF Mesh Locator"

_marker = None
_selection = None
_last_id = ""
_last_type = 0
_last_zoom = True


def parse_id(value):
    value = value.strip()
    if not re.match(r"^[0-9]{1,10}$", value):
        raise ValueError(u"Введите целый положительный ID узла или элемента.")
    identifier = int(value)
    if not 1 <= identifier <= 2147483647:
        raise ValueError(u"Допустимый диапазон ID от 1 до 2147483647.")
    return identifier


def get_mesh_entity(identifier, is_element):
    mesh = ExtAPI.DataModel.MeshDataByName("Global")
    if mesh is None or mesh.NodeCount == 0:
        raise ValueError(u"Сначала сгенерируйте сетку в Mechanical.")
    try:
        if is_element:
            entity = mesh.ElementById(identifier)
        else:
            entity = mesh.NodeById(identifier)
    except Exception:
        ExtAPI.Log.WriteMessage(traceback.format_exc())
        entity = None
    if entity is None or entity.Id != identifier:
        kind = u"Элемент" if is_element else u"Узел"
        raise ValueError(u"%s %d не найден в текущей сетке Global." %
                         (kind, identifier))
    return mesh, entity


def get_nodes(identifier, is_element):
    mesh, entity = get_mesh_entity(identifier, is_element)
    nodes = list(entity.Nodes) if is_element else [entity]
    if not nodes:
        raise ValueError(u"У элемента нет доступных узлов в текущей сетке.")
    return mesh.Unit, [(float(n.X), float(n.Y), float(n.Z)) for n in nodes]


def node_geometry_report(identifier):
    _, node = get_mesh_entity(identifier, False)
    model = ExtAPI.DataModel
    geometry = model.Project.Model.Geometry
    geo_data = model.GeoData

    body_ids = sorted(set(node.BodyIds or []))
    entity_ids = sorted(set(node.GeoEntityIds or []) - set(body_ids))
    lines = [u"Узел %d" % identifier, u"", u"Тела в дереве Geometry"]
    if not body_ids:
        lines.append(u"Сетка Global не вернула связанных тел для этого узла.")

    for body_id in body_ids:
        path = u"Путь к телу недоступен"
        try:
            geo_body = geo_data.GeoEntityById(body_id)
            body = geometry.GetBody(geo_body) if geo_body is not None else None
            if body is not None:
                path = body.GetPath() or body.Name
        except Exception:
            ExtAPI.Log.WriteMessage(traceback.format_exc())
        lines.append(u"%s  [Body ID %d]" % (path, body_id))

    if entity_ids:
        lines.extend([u"", u"Связанные геометрические сущности"])
        for entity_id in entity_ids:
            kind = u"Тип недоступен"
            try:
                entity = geo_data.GeoEntityById(entity_id)
                if entity is not None:
                    kind = unicode(entity.Type)
            except Exception:
                ExtAPI.Log.WriteMessage(traceback.format_exc())
            lines.append(u"%s  [Geo ID %d]" % (kind, entity_id))
    return u"\r\n".join(lines)


def show_geometry_report(owner, report):
    window = Form()
    window.Text = u"MF Mesh Locator — геометрия узла"
    window.ClientSize = Size(710, 350)
    window.StartPosition = FormStartPosition.CenterParent
    window.FormBorderStyle = FormBorderStyle.FixedDialog
    window.MaximizeBox = False
    window.MinimizeBox = False
    window.AutoScaleMode = AutoScaleMode.Font
    details = TextBox(Text=report, Multiline=True, ReadOnly=True, WordWrap=False,
                      ScrollBars=ScrollBars.Both, Location=UIPosition(12, 12),
                      Size=Size(686, 286))
    close = Button(Text=u"Закрыть", Location=UIPosition(591, 309), Size=Size(107, 29))
    close.DialogResult = DialogResult.Cancel
    window.Controls.Add(details)
    window.Controls.Add(close)
    window.CancelButton = close
    try:
        window.ShowDialog(owner)
    finally:
        window.Dispose()


def remove_marker():
    global _marker
    if _marker is not None:
        try:
            _marker.Delete()
        except Exception:
            # Mechanical can recreate or dispose the scene on a tree change.
            ExtAPI.Log.WriteMessage(traceback.format_exc())
        finally:
            _marker = None


def clear_marker(*args):
    global _selection
    remove_marker()
    try:
        if _selection is not None:
            manager = ExtAPI.SelectionManager
            current = manager.CurrentSelection
            selection_type, identifier = _selection
            if (current is not None and current.SelectionType == selection_type
                    and list(current.Ids) == [identifier]):
                manager.ClearSelection()
    except Exception:
        ExtAPI.Log.WriteMessage(traceback.format_exc())
    finally:
        _selection = None
        ExtAPI.Graphics.Redraw()


def set_camera(camera, center, width, height, span, zoom):
    if not zoom:
        return width, height
    width_target = max(span * 4.0, width * 0.18)
    height_target = max(span * 4.0, height * 0.18)
    # Use the same scale factor on both axes to preserve the viewport ratio.
    scale = min(1.0, max(width_target / width, height_target / height))
    old_width = camera.SceneWidth
    old_height = camera.SceneHeight
    camera.FocalPoint = center
    camera.SceneWidth = type(old_width)(old_width.Value * scale, old_width.Unit)
    camera.SceneHeight = type(old_height)(old_height.Value * scale, old_height.Unit)
    return width * scale, height * scale


def graphics_length(quantity, unit):
    return Point.ConvertUnit(Point([quantity.Value, 0.0, 0.0], quantity.Unit),
                             unit).Location[0]


def draw_marker(graphics, points, center, radius, caption):
    global _marker
    layer = graphics.Scene.CreateChildCollection()
    _marker = layer
    layer.Name = TITLE
    layer.DepthTest = False
    factory = layer.Factory3D
    world = graphics.CreateWorldPoint

    if len(points) > 1:
        node_dots = factory.CreatePoint([world(*xyz) for xyz in points], 8.0)
        node_dots.DepthTest = False
        node_dots.Color = YELLOW

    for weight, color in ((6, DARK), (3, YELLOW)):
        for axis in range(3):
            begin, end = list(center), list(center)
            begin[axis] -= radius
            end[axis] += radius
            line = factory.CreatePolyline([world(*begin), world(*end)])
            line.DepthTest = False
            line.LineWeight = weight
            line.Color = color

    label = layer.Factory2D.CreateText(world(*center), "    " + caption)
    label.DepthTest = False
    label.Color = YELLOW


def locate(identifier, is_element, zoom):
    global _selection
    mesh_unit, coordinates = get_nodes(identifier, is_element)
    graphics = ExtAPI.Graphics
    camera = graphics.Camera
    unit = graphics.Unit
    points = [tuple(Point.ConvertUnit(Point(list(xyz), mesh_unit), unit).Location)
              for xyz in coordinates]
    low = [min(xyz[axis] for xyz in points) for axis in range(3)]
    high = [max(xyz[axis] for xyz in points) for axis in range(3)]
    center = [(a + b) * 0.5 for a, b in zip(low, high)]
    span = sum((b - a) ** 2 for a, b in zip(low, high)) ** 0.5
    width = graphics_length(camera.SceneWidth, unit)
    height = graphics_length(camera.SceneHeight, unit)
    if min(width, height) <= 0:
        raise ValueError(u"Откройте модель в графическом окне Mechanical.")

    warnings = []
    selection_type = (SelectionTypeEnum.MeshElements if is_element
                      else SelectionTypeEnum.MeshNodes)
    manager = ExtAPI.SelectionManager
    try:
        selection = manager.CreateSelectionInfo(selection_type)
        selection.Ids = [identifier]
        manager.NewSelection(selection)
        _selection = (selection_type, identifier)
    except Exception:
        ExtAPI.Log.WriteMessage(traceback.format_exc())
        warnings.append(u"Штатное выделение недоступно в текущем режиме.")

    try:
        width, height = set_camera(camera, Point(center, unit),
                                   width, height, span, zoom)
    except Exception:
        ExtAPI.Log.WriteMessage(traceback.format_exc())
        warnings.append(u"Не удалось приблизить выбранное место.")

    remove_marker()
    caption = "%s %d" % ("Element" if is_element else "Node", identifier)
    try:
        draw_marker(graphics, points, center, min(width, height) * 0.04, caption)
    except Exception:
        remove_marker()
        raise
    finally:
        graphics.Redraw()
    return warnings


def show_locator(*args):
    global _last_id, _last_type, _last_zoom
    window = Form()
    window.Text = TITLE
    window.ClientSize = Size(374, 161)
    window.StartPosition = FormStartPosition.CenterParent
    window.FormBorderStyle = FormBorderStyle.FixedDialog
    window.MaximizeBox = False
    window.MinimizeBox = False
    window.AutoScaleMode = AutoScaleMode.Font

    kind_label = Label(Text=u"Тип", Location=UIPosition(16, 18), AutoSize=True)
    kind = ComboBox(Location=UIPosition(110, 14), Size=Size(222, 25))
    kind.DropDownStyle = ComboBoxStyle.DropDownList
    kind.Items.Add(u"Узел / Node")
    kind.Items.Add(u"Элемент / Element")
    kind.SelectedIndex = _last_type
    id_label = Label(Text="ID", Location=UIPosition(16, 50), AutoSize=True)
    id_box = TextBox(Text=_last_id, Location=UIPosition(110, 46), Size=Size(222, 23))
    zoom = CheckBox(Text=u"Центрировать и приблизить",
                    Location=UIPosition(110, 79), AutoSize=True, Checked=_last_zoom)
    find = Button(Text=u"Показать", Location=UIPosition(10, 116), Size=Size(107, 29))
    geometry_button = Button(Text=u"Геометрия", Location=UIPosition(125, 116),
                             Size=Size(107, 29), Enabled=kind.SelectedIndex == 0)
    cancel = Button(Text=u"Отмена", Location=UIPosition(240, 116), Size=Size(107, 29))
    cancel.DialogResult = DialogResult.Cancel

    for control in (kind_label, kind, id_label, id_box, zoom, find, geometry_button, cancel):
        window.Controls.Add(control)
    window.AcceptButton = find
    window.CancelButton = cancel
    window.ActiveControl = id_box
    id_box.SelectAll()

    def find_clicked(sender, event):
        global _last_id, _last_type, _last_zoom
        try:
            identifier = parse_id(id_box.Text)
            warnings = locate(identifier, kind.SelectedIndex == 1, zoom.Checked)
        except ValueError as error:
            MessageBox.Show(window, unicode(error), TITLE)
            id_box.Focus()
            id_box.SelectAll()
            return
        except Exception:
            ExtAPI.Log.WriteMessage(traceback.format_exc())
            MessageBox.Show(window, u"Не удалось построить маркер. Подробности в ACT Log.", TITLE)
            return
        _last_id = str(identifier)
        _last_type = kind.SelectedIndex
        _last_zoom = zoom.Checked
        if warnings:
            MessageBox.Show(window, u"\n".join(warnings), TITLE)
        window.DialogResult = DialogResult.OK

    def update_geometry_button(sender, event):
        geometry_button.Enabled = kind.SelectedIndex == 0

    def geometry_clicked(sender, event):
        global _last_id, _last_type
        try:
            identifier = parse_id(id_box.Text)
            report = node_geometry_report(identifier)
            _last_id = str(identifier)
            _last_type = 0
            show_geometry_report(window, report)
        except ValueError as error:
            MessageBox.Show(window, unicode(error), TITLE)
            id_box.Focus()
            id_box.SelectAll()
        except Exception:
            ExtAPI.Log.WriteMessage(traceback.format_exc())
            MessageBox.Show(window, u"Не удалось прочитать геометрию узла. Подробности в ACT Log.", TITLE)

    kind.SelectedIndexChanged += update_geometry_button
    geometry_button.Click += geometry_clicked
    find.Click += find_clicked
    try:
        window.ShowDialog()
    finally:
        window.Dispose()
