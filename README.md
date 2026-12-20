# MF Mesh Locator

MF Mesh Locator is an ACT extension for **ANSYS Mechanical 2021 R1**. It finds a mesh node or element by ID, marks its location in the graphics window, and shows which geometry bodies a node belongs to.

[Инструкция на русском](README_RU.txt)

## Screenshots

![MF Mesh Locator toolbar in ANSYS Mechanical](screenshots/mechanical-toolbar.webp)

![Find Mesh ID dialog with node 59444 entered](screenshots/find-mesh-id.webp)

The dialog uses Russian labels. The toolbar commands are in English.

## Installation

1. Close Workbench and Mechanical.
2. Copy `MFMeshLocator.xml` and the `MFMeshLocator` folder side by side into `%APPDATA%\Ansys\v211\ACT\extensions`. Create the folder if needed.
3. Start Workbench, load **MFMeshLocator** in the **ACT Extension Manager**, then open Mechanical. The **MF Mesh Locator** tab contains **Find Mesh ID** and **Clear Marker**.

This distribution contains the ACT XML and IronPython source. Your Ansys installation must support loading scripted ACT extensions.

## Usage

1. Generate the mesh and select **Mesh** in the Mechanical tree.
2. Open **Find Mesh ID**, choose **Узел / Node** or **Элемент / Element**, and enter the mesh ID.
3. Click **Показать** (Show) to draw the marker. **Центрировать и приблизить** (Center and zoom) controls the camera. In element mode, the extension also marks the element's nodes.
4. In node mode, click **Геометрия** (Geometry) to list the associated bodies, with their Mechanical tree paths and body IDs. Shared nodes can have multiple bodies. When available, the report also shows the types and IDs of associated geometry entities.
5. Click **Clear Marker** to remove the marker from the graphics window.

The extension searches the current **Global** mesh and marks undeformed coordinates. Regenerating the mesh can change node and element IDs.

## Version

**1.1** adds the node geometry report. The source is intended for **Mechanical 2021 R1** with **ACT and IronPython 2.7**.
