"""GPU status page (owner 12-01): gpu_mgmt's GET /status (hosts, cards, running jobs, queue, counts) plus this
project's own queues (character renders, scene renders). Read only; nothing here touches a job."""
from controller import outfit_render                                 # the character render queue (07's worker)
from controller.era_review import SCENE_QUEUE                        # the scene queue (08's worker)
from core.redis import get_redis                                     # its length
from helper.time import now_ms                                       # when this answer was made
from provider import gpu_mgmt                                        # the scheduler


def overview() -> dict:
    """{at, gpu: gpu_mgmt /status or null, gpu_error, myrealm: {render: counts, scene_queued}}."""
    try:
        gpu, err = gpu_mgmt.status(100), None                        # the first 100 waiting jobs
    except gpu_mgmt.GpuUnavailable as e:                             # scheduler down: the page says so
        gpu, err = None, str(e)
    return {"at": now_ms(), "gpu": gpu, "gpu_error": err,
            "myrealm": {"render": outfit_render.status(), "scene_queued": get_redis().llen(SCENE_QUEUE)}}
