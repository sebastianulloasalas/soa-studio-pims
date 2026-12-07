from fastapi import APIRouter, Depends, Response

from ..project import get as get_project, project_ctx
from ..security import current_user
from ..services import exports

router = APIRouter(prefix="/export", tags=["export"], dependencies=[Depends(current_user), Depends(project_ctx)])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _file(data: bytes, mime: str, name: str) -> Response:
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/soa.xlsx")
def soa_xlsx():
    return _file(exports.soa_xlsx(), XLSX, f"SoA-{get_project()['code']}.xlsx")


@router.get("/soa.pdf")
def soa_pdf():
    return _file(exports.soa_pdf(), "application/pdf", f"SoA-{get_project()['code']}.pdf")


@router.get("/gaps.pdf")
def gaps_pdf():
    return _file(exports.gaps_pdf(), "application/pdf", f"Informe-brechas-{get_project()['code']}.pdf")
